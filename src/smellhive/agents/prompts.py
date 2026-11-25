"""Prompts of the agents: the common part, the part of each smell (SmellPrompt) and
the request of each attempt.
"""

import ast
import tempfile
from dataclasses import dataclass
from pathlib import Path

from langchain_core.tools import ToolException

from smellhive.agents.base import AgentRequest
from smellhive.analysis.smell_detector import MODULE_SCOPE
from smellhive.analysis.structural_analyzer import analyze_structure
from smellhive.context_tools import CodeContext, number_lines
from smellhive.contracts import Occurrence, RefactoringOutput, SmellType

AROUND = 10
MAX_CLASS_LINES = 80
MAX_MODULE_LINES = 60
MAX_SUMMARY_CHARS = 200


@dataclass(frozen=True)
class Example:
    """Worked example of the prompt (few-shot)"""

    files: dict[str, str]
    occurrence: Occurrence
    output: RefactoringOutput

    def write(self, directory: str | Path) -> Path:
        root = Path(directory)
        for file, source in self.files.items():
            path = root / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8", newline="\n")
        return root


@dataclass(frozen=True)
class SmellPrompt:
    """Part of the system prompt that is specific to one smell."""

    smell_type: SmellType
    detection: str  # how DPy detects the smell
    technique: str  # refactoring that removes it
    rules: tuple[str, ...]  # precautions specific to the smell
    example: Example


COMMON_RULES = (
    "Change only what is needed to remove this occurrence. Leave other code, "
    "other smells, comments and formatting as they are.",
    "Preserve behavior: the same results, side effects and exceptions for every "
    "input. Keep public names and signatures unless the refactoring requires "
    "changing them.",
    "Do not create other smells. DPy also reports statements over 100 "
    "characters, names over 30 characters, functions over 40 lines, more than 5 "
    "parameters, cyclomatic complexity over 6, if/elif/while conditions with "
    "more than 2 and/or operators, lambdas over 80 characters, chains of 4 or "
    "more names (a.b.c.d; self is not counted), numbers other than 0 and 1 "
    "inside functions, except blocks with only pass or a return, and match "
    "statements without a default case.",
    "Edit test files only when the refactoring requires it, for example to "
    "follow a renamed function. Edits that remove or skip tests, remove "
    "assertions or change expected values are rejected.",
)

SYSTEM = """\
You are a refactoring agent specialized in the "{smell_type}" code smell. You \
remove one occurrence of it from a Python project without changing the \
program's behavior.

# How DPy detects "{smell_type}"
{detection}

# How to remove it
{technique}

# Rules
{rules}

# Context and tools
The request shows the occurrence, the code around it with line numbers, the \
start of the module up to its first function or class (docstring, comments, \
imports) and its other module-level assignments, an outline of the module, \
the files that import it and the tests that will run after your change. This \
is usually enough: call the tools only for what the request does not show, \
such as the callers of a function you change. The tools are read_function, \
read_lines, list_symbols, find_references (callers and uses of a name), \
find_definition (the file where a class or function is defined) and \
related_tests.

# Answer
Call {output_tool} with:
- plan: your reasoning, written before the edits: (1) what DPy reports and \
where; (2) the refactoring you will apply; (3) other code that must change \
(callers, imports, tests), if any; (4) why behavior is preserved.
- edits: replacements applied in order, all or none. Copy old_code exactly \
from the current file, with its indentation, and make it match only one \
place, adding neighboring lines if needed. Never include the line-number \
prefix of the listings: for the listed line "  32 |     return x", old_code \
is "    return x". To insert code, put an existing line in old_code and repeat \
it in new_code next to the new lines.
- justification: one or two sentences for the commit message.

Your edits are applied, the code is compiled, DPy analyzes the file again and \
the tests run. If any step fails, the files are restored and you receive the \
error in a new request, with a summary of the earlier failures: fix that error \
in your next answer.

# Example
<request>
{example_request}
</request>
<answer>
{example_answer}
</answer>
"""


def system_prompt(prompt: SmellPrompt) -> str:
    return SYSTEM.format(
        smell_type=prompt.smell_type,
        detection=prompt.detection,
        technique=prompt.technique,
        rules="\n".join(f"- {rule}" for rule in (*COMMON_RULES, *prompt.rules)),
        output_tool=RefactoringOutput.__name__,
        example_request=render_example(prompt.example),
        example_answer=prompt.example.output.model_dump_json(indent=2),
    )


def render_request(request: AgentRequest, context: CodeContext) -> str:
    """Message of an attempt: the occurrence, the code around it and, from the 2nd
    attempt on, the previous answer and the error."""
    o, structure = request.occurrence, request.structure
    lines = (
        f"{o.line_start}"
        if o.line_end in (None, o.line_start)
        else f"{o.line_start}-{o.line_end}"
    )
    sections = [
        "## Occurrence\n"
        f"- id: {o.occurrence_id}\n"
        f"- smell: {o.smell_type}\n"
        f"- DPy: {o.details}\n"
        f"- file: {o.file}\n"
        f"- scope: {_scope(o)}\n"
        f"- line: {lines}",
        f"## Code\n{_code(o, context)}",
        f"## Module start and assignments\n{_module_level(context, o.file)}",
        f"## Outline\n{structure.outline.render()}",
        "## Project\n"
        f"- files that import {o.file}: {_names(structure.importers)}\n"
        f"- tests that will run: {_names(structure.related_tests)}",
    ]
    if request.previous:
        sections.append(_feedback(request))
    return "\n\n".join(sections)


def render_example(example: Example) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        root = example.write(tmp)
        request = AgentRequest(
            occurrence=example.occurrence,
            structure=analyze_structure(root, example.occurrence.file),
            attempt=1,
        )
        return render_request(request, CodeContext(root))


def qualified_name(o: Occurrence) -> str:
    return f"{o.class_name}.{o.function_name}" if o.class_name else o.function_name


def _scope(o: Occurrence) -> str:
    if o.function_name != MODULE_SCOPE:
        return qualified_name(o)
    return f"class {o.class_name}" if o.class_name else "module level"


def _code(o: Occurrence, context: CodeContext) -> str:
    """The function of the occurrence; outside functions, the class, if it is short,
    or the lines around it."""
    in_function = o.function_name != MODULE_SCOPE
    name = qualified_name(o) if in_function else o.class_name
    if name:
        try:
            code = context.read_function(o.file, name)
            if in_function or code.count("\n") <= MAX_CLASS_LINES:
                return code
        except ToolException:
            pass  # not found: show the lines around it
    line = o.line_start or 1
    return context.read_lines(o.file, line - AROUND, (o.line_end or line) + AROUND)


def _module_level(context: CodeContext, file: str) -> str:
    """The start of the module, with the exact text of the imports so that the agent
    knows where to insert a new one, and the module-level assignments, where the
    constants are."""
    text = (context.root / file).read_text(encoding="utf-8")
    lines, body = text.splitlines(), ast.parse(text).body
    assignments = {
        n
        for node in body
        if isinstance(node, ast.Assign | ast.AnnAssign | ast.AugAssign)
        for n in range(node.lineno, node.end_lineno + 1)
    }
    numbers = sorted(_start_lines(lines, body) | assignments)
    if not numbers:
        return "none"
    shown = number_lines(lines, numbers[:MAX_MODULE_LINES])
    if len(numbers) > MAX_MODULE_LINES:
        shown += "\n(more lines omitted; use read_lines to see them)"
    return shown


def _start_lines(lines: list[str], body: list[ast.stmt]) -> set[int]:
    """Lines before the first function or class (docstring, comments, imports),
    without the blank lines just before it."""
    end = next(
        (
            min([node.lineno, *(d.lineno for d in node.decorator_list)])
            for node in body
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
        ),
        len(lines) + 1,
    )
    while end > 1 and not lines[end - 2].strip():
        end -= 1
    return set(range(1, end))


def _feedback(request: AgentRequest) -> str:
    previous = request.previous
    answer = (
        previous.output.model_dump_json(indent=2)
        if previous.output
        else "(no valid answer)"
    )
    text = (
        f"## Attempt {request.attempt}: the previous attempt failed\n"
        "The files were restored to their original state.\n"
        f"- reason: {previous.reason}\n"
        f"- error:\n{previous.error}\n\n"
        f"Previous answer:\n{answer}\n\n"
    )
    if not request.earlier:
        return text + "Write a new answer that fixes this error."
    history = "\n".join(
        f"- attempt {n}, {a.reason}: {_summary(a.error)}"
        for n, a in enumerate(request.earlier, start=1)
    )
    return (
        f"{text}Earlier attempts, which also failed:\n{history}\n\n"
        "Write a new answer that fixes this error without repeating the earlier "
        "failures."
    )


def _summary(error: str) -> str:
    """The error on a single line, shortened, for the history of the attempts."""
    text = " ".join(error.split())
    if len(text) <= MAX_SUMMARY_CHARS:
        return text
    return text[:MAX_SUMMARY_CHARS] + "..."


def _names(items: list[str]) -> str:
    return ", ".join(items) or "none"

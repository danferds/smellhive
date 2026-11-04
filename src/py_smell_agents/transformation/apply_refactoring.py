"""ApplyRefactoring: aplica nos arquivos o RefactoringOutput do agente."""

import ast
import difflib
import re
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

from py_smell_agents.analysis.smell_detector import MODULE_SCOPE
from py_smell_agents.analysis.structural_analyzer import find_definition
from py_smell_agents.contracts import Occurrence, Reason, RefactoringOutput
from py_smell_agents.project_index import is_test_file
from py_smell_agents.transformation.edit_guard import weakened_tests

HINT_MIN_RATIO = 0.6
HINT_CANDIDATES = 20
LINE_NUMBER = re.compile(r"^ *\d+ ?\| ?")  # prefixo das listagens: "  32 | "


@dataclass(frozen=True)
class ApplyResult:
    files_changed: list[str] = field(default_factory=list)
    reason: Reason | None = None
    error: str | None = None

    @property
    def applied(self) -> bool:
        return self.reason is None


class EditError(Exception):
    pass


class SnippetNotFound(EditError):
    def __init__(self, old_lines: list[str]):
        super().__init__("old_code was not found.")
        self.old_lines = old_lines


def apply_refactoring(
    repo_root: str | Path, output: RefactoringOutput, occurrence: Occurrence
) -> ApplyResult:
    root = Path(repo_root).resolve()
    originals: dict[Path, str] = {}
    newlines: dict[Path, str] = {}
    texts: dict[Path, str] = {}
    for number, edit in enumerate(output.edits, 1):
        try:
            path = _path(root, edit.file)
            if path not in texts:
                originals[path], newlines[path] = _read(path)
                texts[path] = originals[path]
            scope = None
            if _rel(root, path) == occurrence.file:
                scope = _function_scope(texts[path], occurrence)
            texts[path] = _replace(texts[path], edit.old_code, edit.new_code, scope)
        except EditError as e:
            hint = ""
            if isinstance(e, SnippetNotFound):
                hint = _closest(originals[path].split("\n"), e.old_lines)
            return ApplyResult(
                reason="snippet_not_found",
                error=f"Edit {number} ({edit.file}): {e}{hint}",
            )

    changed = {path: text for path, text in texts.items() if text != originals[path]}
    problems = [
        f"{_rel(root, path)}: {problem}"
        for path, text in changed.items()
        if is_test_file(path)
        for problem in weakened_tests(originals[path], text)
    ]
    if problems:
        return ApplyResult(
            reason="tests_weakened",
            error="Edits to test files must not change what the tests check:\n"
            + "\n".join(problems),
        )

    for path, text in changed.items():
        path.write_bytes(text.replace("\n", newlines[path]).encode("utf-8"))
    return ApplyResult(files_changed=sorted(_rel(root, path) for path in changed))


def _replace(text: str, old: str, new: str, scope: tuple[int, int] | None) -> str:
    old, new = old.replace("\r\n", "\n"), new.replace("\r\n", "\n")
    if not old.strip():
        raise EditError(
            "old_code is empty. To insert code, put an existing line next to the "
            "insertion point in old_code (for an import, the last import or the "
            "module docstring) and repeat it in new_code with the new lines."
        )
    try:
        return _replace_snippet(text, old, new, scope)
    except SnippetNotFound:
        if not _has_line_numbers(old):
            raise
    return _replace_snippet(
        text, _strip_line_numbers(old), _strip_line_numbers(new), scope
    )


def _replace_snippet(
    text: str, old: str, new: str, scope: tuple[int, int] | None
) -> str:
    starts = _find_all(text, old)
    if starts:
        lines = [text.count("\n", 0, start) + 1 for start in starts]
        start = _pick(starts, lines, scope)
        return text[:start] + new + text[start + len(old) :]

    # Tolerante: compara linha a linha, ignorando a indentação base e os
    # espaços no fim das linhas; o new_code recebe a indentação do arquivo.
    lines = text.split("\n")
    old_lines = _trim(old.split("\n"))
    size = len(old_lines)
    first = old_lines[0].strip()
    matches = [
        i
        for i in range(len(lines) - size + 1)
        if lines[i].strip() == first
        and _dedented(lines[i : i + size]) == _dedented(old_lines)
    ]
    if matches:
        i = _pick(matches, [i + 1 for i in matches], scope)
        indent = lines[i][: len(lines[i]) - len(lines[i].lstrip())]
        return "\n".join([*lines[:i], *_reindent(new, indent), *lines[i + size :]])

    raise SnippetNotFound(old_lines)


def _find_all(text: str, snippet: str) -> list[int]:
    starts, start = [], text.find(snippet)
    while start != -1:
        starts.append(start)
        start = text.find(snippet, start + 1)
    return starts


def _pick(candidates: list, lines: list[int], scope: tuple[int, int] | None):
    if len(candidates) == 1:
        return candidates[0]
    if scope:
        inside = [
            c
            for c, line in zip(candidates, lines, strict=True)
            if scope[0] <= line <= scope[1]
        ]
        if len(inside) == 1:
            return inside[0]
    where = ", ".join(map(str, lines))
    raise EditError(
        f"old_code matches {len(candidates)} places (lines {where}); include more "
        "surrounding lines so that it matches only one."
    )


def _function_scope(text: str, occurrence: Occurrence) -> tuple[int, int] | None:
    """Linhas atuais da função da ocorrência, que podem ter se deslocado."""
    if occurrence.function_name == MODULE_SCOPE:
        return None
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    name = occurrence.function_name
    qualified = f"{occurrence.class_name}.{name}" if occurrence.class_name else name
    node = find_definition(tree, qualified) or find_definition(tree, name)
    if node is None:
        return None
    first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
    return first, node.end_lineno


def _has_line_numbers(code: str) -> bool:
    lines = [line for line in code.split("\n") if line.strip()]
    return all(LINE_NUMBER.match(line) for line in lines)


def _strip_line_numbers(code: str) -> str:
    return "\n".join(LINE_NUMBER.sub("", line, count=1) for line in code.split("\n"))


def _trim(lines: list[str]) -> list[str]:
    """Remove as linhas em branco do começo e do fim."""
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


def _dedented(lines: list[str]) -> list[str]:
    return textwrap.dedent("\n".join(line.rstrip() for line in lines)).split("\n")


def _reindent(code: str, indent: str) -> list[str]:
    lines = _trim(code.split("\n"))
    if not lines:
        return []
    return [indent + line if line else "" for line in _dedented(lines)]


def _closest(lines: list[str], old_lines: list[str]) -> str:
    size = len(old_lines)
    target = "\n".join(line.strip() for line in old_lines)
    windows = [
        (i, "\n".join(line.strip() for line in lines[i : i + size]))
        for i in range(max(len(lines) - size + 1, 1))
    ]
    quick = sorted(
        windows,
        key=lambda w: difflib.SequenceMatcher(None, target, w[1]).quick_ratio(),
        reverse=True,
    )[:HINT_CANDIDATES]
    ratio, i = max(
        (difflib.SequenceMatcher(None, target, w[1]).ratio(), w[0]) for w in quick
    )
    if ratio < HINT_MIN_RATIO:
        return " Use read_function or read_lines to copy the current code exactly."
    end = min(i + size, len(lines))
    where = f"line {end}" if end == i + 1 else f"lines {i + 1}-{end}"
    snippet = "\n".join(f"{n:>4} | {lines[n - 1]}" for n in range(i + 1, end + 1))
    return f" The most similar code is at {where}:\n{snippet}"


def _path(root: Path, file: str) -> Path:
    path = (root / file).resolve()
    if not path.is_relative_to(root):
        raise EditError("the file is outside the repository.")
    if not path.is_file():
        raise EditError("the file does not exist; creating files is not supported.")
    return path


def _read(path: Path) -> tuple[str, str]:
    """Texto com quebras de linha \\n e a quebra original do arquivo."""
    try:
        raw = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as e:
        raise EditError("the file is not UTF-8 text.") from e
    newline = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n"), newline


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()

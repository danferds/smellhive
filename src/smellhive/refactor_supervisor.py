"""RefactorSupervisor: order of the occurrences, agent of each smell type and
tracking of the pending occurrences after each refactoring.
"""

import ast
import difflib
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel

from smellhive.agents.base import RefactoringAgent
from smellhive.agents.complex_conditional import ComplexConditionalAgent
from smellhive.agents.complex_method import ComplexMethodAgent
from smellhive.agents.empty_catch import EmptyCatchAgent
from smellhive.agents.long_identifier import LongIdentifierAgent
from smellhive.agents.long_lambda import LongLambdaAgent
from smellhive.agents.long_message_chain import LongMessageChainAgent
from smellhive.agents.long_method import LongMethodAgent
from smellhive.agents.long_parameter import LongParameterAgent
from smellhive.agents.long_statement import LongStatementAgent
from smellhive.agents.magic_number import MagicNumberAgent
from smellhive.agents.missing_default import MissingDefaultAgent
from smellhive.agents.smell_agent import SmellAgent
from smellhive.config import get_llm
from smellhive.contracts import Occurrence, SmellType
from smellhive.transformation.smell_recheck import occurrence_key

AGENTS: dict[SmellType, type[SmellAgent]] = {
    "Complex conditional": ComplexConditionalAgent,
    "Complex method": ComplexMethodAgent,
    "Empty catch block": EmptyCatchAgent,
    "Long identifier": LongIdentifierAgent,
    "Long Lambda Function": LongLambdaAgent,
    "Long message chain": LongMessageChainAgent,
    "Long method": LongMethodAgent,
    "Long parameter list": LongParameterAgent,
    "Long statement": LongStatementAgent,
    "Magic number": MagicNumberAgent,
    "Missing default": MissingDefaultAgent,
}

# Resolved with Extract Method, which moves code to new functions.
LAST: tuple[SmellType, ...] = ("Long method", "Complex method")


class TrackedOccurrence(BaseModel):
    original: Occurrence  # from the initial detection: id and line of the records
    current: Occurrence  # the same occurrence in the most recent detection


def make_agent(
    smell_type: SmellType, repo_root: str | Path, temperature: float
) -> RefactoringAgent:
    return AGENTS[smell_type](get_llm(temperature), repo_root)


def processing_order(occurrences: list[Occurrence]) -> list[Occurrence]:
    """Local smells first and, last, Long method and Complex method; in each group,
    in line order."""
    return sorted(occurrences, key=lambda o: (o.smell_type in LAST, o.line_start or 0))


def line_mapper(before: str, after: str) -> Callable[[int], int]:
    """For each line of the old text, the corresponding line in the new one."""
    old, new = before.splitlines(), after.splitlines()
    blocks = difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()

    def new_line(line: int) -> int:
        i = line - 1
        for tag, i1, i2, j1, j2 in blocks:
            if i1 <= i < i2:
                if tag == "equal":
                    return j1 + i - i1 + 1
                return min(j1 + i - i1, max(j2 - 1, j1)) + 1  # changed block
        return line + len(new) - len(old)

    return new_line


def renamed_functions(
    before: str, after: str, new_line: Callable[[int], int]
) -> dict[str, str]:
    """Renamed functions (Long identifier): the old def, mapped to the new text by
    the diff, lands on a def with another name, and the old name is gone."""
    old, new = _definitions(before), _definitions(after)
    renames = {}
    for line, name in old.items():
        new_name = new.get(new_line(line), name)
        if (
            new_name != name
            and name not in new.values()
            and new_name not in old.values()
        ):
            renames[name] = new_name
    return renames


def follow(
    pending: list[TrackedOccurrence],
    detection: list[Occurrence],
    new_line: Callable[[int], int],
    renames: dict[str, str] | None = None,
) -> tuple[list[TrackedOccurrence], list[TrackedOccurrence]]:
    """Find the pending occurrences again in the new detection."""
    renames = renames or {}

    def key(o: Occurrence) -> tuple[str, str, str, str]:
        smell_type, class_name, function, detail = occurrence_key(o)
        return smell_type, class_name, renames.get(function, function), detail

    pairs = sorted(
        (abs(new_line(t.current.line_start or 0) - (c.line_start or 0)), i, j)
        for i, t in enumerate(pending)
        for j, c in enumerate(detection)
        if occurrence_key(c) == key(t.current)
    )
    matched: dict[int, int] = {}
    used: set[int] = set()
    for _, i, j in pairs:
        if i not in matched and j not in used:
            matched[i] = j
            used.add(j)
    kept = [
        t.model_copy(update={"current": detection[matched[i]]})
        for i, t in enumerate(pending)
        if i in matched
    ]
    removed = [t for i, t in enumerate(pending) if i not in matched]
    return kept, removed


def _definitions(text: str) -> dict[int, str]:
    """Line and name of each function and method of the text."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {}
    return {
        node.lineno: node.name
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    }

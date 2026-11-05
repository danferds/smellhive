"""Validação de uma tentativa: Sintaxe ∧ SmellRemovido ∧ Testes.

Os três critérios são registrados separadamente. As mensagens de erro vão para
o agente na tentativa seguinte.
"""

from dataclasses import dataclass, field
from pathlib import Path

from py_smell_agents.contracts import Occurrence, Reason, TestSummary
from py_smell_agents.project_index import find_related_tests
from py_smell_agents.transformation.smell_recheck import recheck_smell
from py_smell_agents.transformation.targeted_test_runner import (
    TestBaseline,
    broken_tests,
    run_tests,
)
from py_smell_agents.workspace_manager import WorkspaceManager


@dataclass(frozen=True)
class ValidationResult:
    syntax_ok: bool
    smell_removed: bool | None = None
    tests_ok: bool | None = None
    reason: Reason | None = None
    error: str | None = None
    tests: TestSummary | None = None
    smells_introduced: dict[str, int] = field(default_factory=dict)
    smells_after: list[Occurrence] = field(default_factory=list)

    @property
    def success(self) -> bool:
        return self.reason is None


def check_syntax(repo_root: str | Path, files: list[str]) -> str | None:
    """SyntaxCheck: compila os arquivos Python alterados, sem executá-los."""
    errors = []
    for file in files:
        if not file.endswith(".py"):
            continue
        source = (Path(repo_root) / file).read_text(encoding="utf-8")
        try:
            compile(source, file, "exec", dont_inherit=True)
        except SyntaxError as e:
            lines = source.splitlines()
            line = e.lineno or 0
            code = e.text or (lines[line - 1] if 0 < line <= len(lines) else "")
            errors.append(f"{file}, line {e.lineno}: {e.msg}\n    {code.strip()}")
    return "\n".join(errors) or None


def validate(
    workspace: WorkspaceManager,
    occurrence: Occurrence,
    smells_before: list[Occurrence],
    files_changed: list[str],
    baseline: TestBaseline,
) -> ValidationResult:
    root = workspace.path
    if error := check_syntax(root, files_changed):
        return ValidationResult(syntax_ok=False, reason="syntax_error", error=error)

    recheck = recheck_smell(root, occurrence, smells_before)

    selected = find_related_tests(root, [occurrence.file, *files_changed])
    baseline.ensure(selected)
    after = run_tests(root, sorted(baseline.files | set(selected)), baseline.python)
    broken = broken_tests(baseline, after)
    outcomes = list(after.outcomes.values())
    summary = TestSummary(
        selected=len(outcomes),
        passed=outcomes.count("passed"),
        failed=outcomes.count("failed") + outcomes.count("error"),
        broken=len(broken),
    )

    reason, errors = None, []
    if broken:
        reason = "tests_failed"
        errors.append(
            "These tests passed before the refactoring and fail now: "
            + ", ".join(broken)
            + "\n\nEnd of the pytest output:\n"
            + after.output
        )
    if not recheck.removed:
        reason = reason or "smell_not_removed"
        if not recheck.remaining and recheck.moved:
            details = "; ".join(o.details for o in recheck.moved)
            errors.append(
                f"The smell was moved, not removed. DPy now reports: {details} "
                "Remove it instead of moving it to other code."
            )
        else:
            details = "; ".join(o.details for o in recheck.remaining)
            errors.append(
                f"DPy still reports the smell: {details or occurrence.details}"
            )
    return ValidationResult(
        syntax_ok=True,
        smell_removed=recheck.removed,
        tests_ok=not broken,
        reason=reason,
        error="\n\n".join(errors) or None,
        tests=summary,
        smells_introduced=recheck.introduced,
        smells_after=recheck.current,
    )

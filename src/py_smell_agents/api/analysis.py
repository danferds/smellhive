"""Situação do arquivo antes da refatoração: código, smells do DPy e testes."""

import sys
from pathlib import Path

from py_smell_agents.analysis.smell_detector import detect_occurrences
from py_smell_agents.api.models import Analysis, RelatedTests
from py_smell_agents.project_index import find_related_tests
from py_smell_agents.refactor_supervisor import processing_order
from py_smell_agents.transformation.targeted_test_runner import (
    baseline_problem,
    run_tests,
    uncollected,
)
from py_smell_agents.workspace_manager import uncommitted_python


def analyze(repo: Path, target_file: str, python: str | None = None) -> Analysis:
    tests = find_related_tests(repo, [target_file])
    run = run_tests(repo, tests, python or sys.executable)
    occurrences = detect_occurrences(repo, target_file)
    return Analysis(
        source=(repo / target_file).read_text(encoding="utf-8"),
        occurrences=occurrences,
        order=[o.occurrence_id for o in processing_order(occurrences)],
        tests=RelatedTests(
            files=[t.relative_to(repo).as_posix() for t in tests],
            outcomes=run.outcomes,
            output=run.output,
            problem=baseline_problem(target_file, run),
            uncollected=uncollected(run),
        ),
        uncommitted=uncommitted_problem(repo),
    )


def uncommitted_problem(repo: Path, shown: int = 5) -> str | None:
    """Aviso quando há arquivos Python sem commit: a interface mostra o código da
    pasta, mas a refatoração parte do último commit."""
    files = uncommitted_python(repo)
    if not files:
        return None
    listed = ", ".join(files[:shown])
    more = f" e mais {len(files) - shown}" if len(files) > shown else ""
    return (
        f"O repositório tem mudanças sem commit em arquivos Python ({listed}{more}). "
        "A refatoração parte do último commit; faça o commit antes de refatorar."
    )

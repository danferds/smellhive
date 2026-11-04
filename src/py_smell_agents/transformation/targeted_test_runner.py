"""Execução do pytest para verificar se a refatoração de uma ocorrência de smell
quebrou os testes dos arquivos modificados.
"""

import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from py_smell_agents.project_index import find_related_tests, resolve_path
from py_smell_agents.workspace_manager import WorkspaceManager

OUTPUT_TAIL_CHARS = 4000
SECRET_PREFIXES = ("LLM_", "OPENAI_", "LANGSMITH_", "LANGCHAIN_")


@dataclass(frozen=True)
class TestRun:
    test_files: list[str]
    exit_code: int
    outcomes: dict[str, str] = field(default_factory=dict)
    output: str = ""

    @property
    def passed(self) -> bool:
        return self.exit_code == 0


def run_tests(
    project_root: str | Path,
    test_files: list[str | Path],
    python: str = sys.executable,
    timeout: int = 600,
) -> TestRun:
    """Roda o pytest nos arquivos de teste, com o interpretador do projeto alvo."""
    root = Path(project_root).resolve()
    files = [str(resolve_path(root, f)) for f in test_files]
    if not files:
        return TestRun(test_files=[], exit_code=5, output="Nenhum teste relacionado.")

    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.xml"
        cmd = [
            python,
            "-m",
            "pytest",
            *files,
            "-q",
            "-p",
            "no:cacheprovider",
            f"--junitxml={report}",
            "-o",
            "junit_family=xunit2",
        ]
        try:
            proc = subprocess.run(
                cmd,
                cwd=root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                env=_test_env(),
            )
        except subprocess.TimeoutExpired:
            return TestRun(
                test_files=files,
                exit_code=-1,
                output=f"pytest excedeu o tempo limite de {timeout}s.",
            )
        outcomes = _parse_junit(report) if report.exists() else {}

    output = (proc.stdout + proc.stderr)[-OUTPUT_TAIL_CHARS:]
    return TestRun(files, proc.returncode, outcomes, output)


class TestBaseline:
    """Resultado dos testes antes da refatoração de uma ocorrência.

    Começa pelos testes relacionados ao arquivo alvo. Se a refatoração alterar
    outros arquivos, os testes que faltarem rodam sobre o código sem as
    alterações antes da comparação.
    """

    __test__ = False

    def __init__(
        self,
        workspace: WorkspaceManager,
        python: str = sys.executable,
        files: list[str | Path] = (),
        outcomes: dict[str, str] | None = None,
    ):
        self.workspace = workspace
        self.python = python
        self.files: set[Path] = {Path(f) for f in files}
        self.outcomes: dict[str, str] = dict(outcomes or {})

    @classmethod
    def for_target(
        cls, workspace: WorkspaceManager, target_file: str, python: str = sys.executable
    ) -> "TestBaseline":
        baseline = cls(workspace, python)
        baseline.ensure(find_related_tests(workspace.path, [target_file]))
        return baseline

    def ensure(self, test_files: list[Path]) -> None:
        missing = sorted(set(test_files) - self.files)
        if not missing:
            return
        with self.workspace.pristine():
            run = run_tests(self.workspace.path, missing, self.python)
        self.outcomes.update(run.outcomes)
        self.files.update(missing)


def broken_tests(before: TestRun | TestBaseline, after: TestRun) -> list[str]:
    """Testes que passavam antes da refatoração e não passam depois
    (falharam, deram erro ou deixaram de ser coletados)."""
    return sorted(
        test
        for test, outcome in before.outcomes.items()
        if outcome == "passed" and after.outcomes.get(test) != "passed"
    )


def _test_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(SECRET_PREFIXES)}
    return env | {"PYTHONDONTWRITEBYTECODE": "1"}


def _parse_junit(report: Path) -> dict[str, str]:
    outcomes = {}
    for case in ET.parse(report).getroot().iter("testcase"):
        test_id = f"{case.get('classname')}::{case.get('name')}"
        outcome = "passed"
        for child in case:
            if child.tag in ("failure", "error", "skipped"):
                outcome = "failed" if child.tag == "failure" else child.tag
                break
        outcomes[test_id] = outcome
    return outcomes

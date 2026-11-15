"""Execução do pytest para verificar se a refatoração de uma ocorrência de smell
quebrou os testes dos arquivos modificados.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from py_smell_agents.analysis.smell_detector import PROJECT_ROOT
from py_smell_agents.project_index import find_related_tests, resolve_path
from py_smell_agents.workspace_manager import WorkspaceManager

OUTPUT_TAIL_CHARS = 4000
SECRET_PREFIXES = ("LLM_", "OPENAI_", "LANGSMITH_", "LANGCHAIN_")
UNSTABLE_TESTS = PROJECT_ROOT / "config" / "testes_instaveis.json"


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
            "--continue-on-collection-errors",
            "--maxfail=0",
            "-p",
            "no:cacheprovider",
            f"--junitxml={report}",
            "-o",
            "junit_family=xunit2",
            *(f"--deselect={test}" for test in unstable_tests(root)),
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
                env=project_env(root, python),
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
            root = self.workspace.path
            existing = [f for f in missing if resolve_path(root, f).is_file()]
            run = run_tests(root, existing, self.python)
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


def uncollected(run: TestRun) -> list[str]:
    """Módulos de teste que o pytest não conseguiu importar (erro de coleta)."""
    return sorted(
        test.split("::", 1)[1]
        for test, outcome in run.outcomes.items()
        if test.startswith("::") and outcome == "error"
    )


def baseline_problem(target_file: str, run: TestRun) -> str | None:
    """Por que os testes relacionados não validariam a refatoração do arquivo;
    None se ao menos um deles passa antes dela."""
    if not run.test_files:
        return (
            f"Nenhum teste relacionado a {target_file}; a refatoração não teria "
            "como ser validada."
        )
    outcomes = list(run.outcomes.values())
    if "passed" in outcomes:
        return None
    if not outcomes or uncollected(run):
        cause = _first_error(run.output)
        return (
            "Os testes relacionados não rodam antes da refatoração"
            + (f" ({cause})" if cause else "")
            + ". Configure o ambiente virtual do projeto, com as dependências "
            "e o pytest."
        )
    return (
        f"Nenhum dos {len(outcomes)} testes relacionados passa antes da "
        "refatoração; não há como saber se ela quebra algo."
    )


def _first_error(output: str) -> str | None:
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    for line in lines:
        if found := re.match(r"E\s+(\w+(?:Error|Exception)\b.*)", line):
            return found.group(1)
    return lines[-1] if lines else None


def unstable_tests(root: Path) -> list[str]:
    """Testes do projeto que passam ou falham por acaso e ficam de fora de todas
    as rodadas (config/testes_instaveis.json, pelo nome do repositório)."""
    original = _original_repo(root)
    if original is None or not UNSTABLE_TESTS.is_file():
        return []
    listed = json.loads(UNSTABLE_TESTS.read_text(encoding="utf-8"))
    return sorted(listed.get(original.name, {}))


def project_env(root: Path | None = None, python: str | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(SECRET_PREFIXES)}
    paths = []
    if root:
        editable = _editable_dirs(root, python) if python else []
        candidates = dict.fromkeys([root / "src", root, *editable])
        paths = [str(p) for p in candidates if p.is_dir()]
    if env.get("PYTHONPATH"):
        paths.append(env["PYTHONPATH"])
    if paths:
        env["PYTHONPATH"] = os.pathsep.join(paths)
    return env | {"PYTHONDONTWRITEBYTECODE": "1"}


def _editable_dirs(root: Path, python: str) -> list[Path]:
    """As pastas que os .pth do ambiente põem no caminho de importação e que
    ficam no repositório original, trocadas pelas mesmas pastas em root."""
    original = _original_repo(root)
    if original is None:
        return []
    dirs = []
    for path in _pth_dirs(python):
        try:
            dirs.append(root / path.resolve().relative_to(original))
        except ValueError:
            continue
    return dirs


def _original_repo(root: Path) -> Path | None:
    """O repositório de onde saiu a cópia de trabalho (git worktree), ou o
    próprio root se ele for o repositório."""
    proc = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return None
    return Path(proc.stdout.strip()).resolve().parent


def _pth_dirs(python: str) -> list[Path]:
    proc = subprocess.run(
        [python, "-I", "-c", "import site; print('\\n'.join(site.getsitepackages()))"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return []
    dirs = []
    for site_dir in proc.stdout.splitlines():
        for pth in sorted(Path(site_dir).glob("*.pth")):
            for line in pth.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if line and not line.startswith(("#", "import ", "import\t")):
                    dirs.append(Path(site_dir, line))
    return dirs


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

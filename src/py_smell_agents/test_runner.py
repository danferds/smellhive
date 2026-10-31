"""Execução do pytest para verificar se a refatoração de uma ocorrência de smell
quebrou os testes dos arquivos modificados.
"""

import ast
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "venv", "env", "build", "dist", "node_modules"}
OUTPUT_TAIL_CHARS = 4000


@dataclass(frozen=True)
class TestRun:
    test_files: list[str]
    exit_code: int
    outcomes: dict[str, str] = field(default_factory=dict)
    output: str = ""

    @property
    def passed(self) -> bool:
        return self.exit_code == 0


def find_related_tests(
    project_root: str | Path, modified_files: list[str | Path]
) -> list[Path]:
    """Retorna os arquivos de teste afetados pelos arquivos modificados.

    Um arquivo é afetado se foi modificado ou se importa, direta ou
    indiretamente, um arquivo modificado.
    """
    root = Path(project_root).resolve()
    sources = _python_files(root)
    affected = _dependents(root, sources, {_resolve(root, f) for f in modified_files})
    stems = {f.stem for f in affected}
    return [
        f
        for f in sources
        if _is_test_file(f) and (f in affected or _tested_stem(f) in stems)
    ]


def run_tests(
    project_root: str | Path,
    test_files: list[str | Path],
    python: str = sys.executable,
    timeout: int = 600,
) -> TestRun:
    """Roda o pytest nos arquivos de teste, com o interpretador do projeto alvo."""
    root = Path(project_root).resolve()
    files = [str(_resolve(root, f)) for f in test_files]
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
                cmd, cwd=root, capture_output=True, text=True, timeout=timeout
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


def broken_tests(before: TestRun, after: TestRun) -> list[str]:
    """Testes que passavam antes da refatoração e não passam depois
    (falharam, deram erro ou deixaram de ser coletados)."""
    return sorted(
        test
        for test, outcome in before.outcomes.items()
        if outcome == "passed" and after.outcomes.get(test) != "passed"
    )


def _resolve(root: Path, path: str | Path) -> Path:
    path = Path(path)
    return (path if path.is_absolute() else root / path).resolve()


def _python_files(root: Path) -> list[Path]:
    return sorted(
        p
        for p in root.rglob("*.py")
        if not SKIP_DIRS.intersection(p.relative_to(root).parts)
    )


def _is_test_file(file: Path) -> bool:
    return file.name.startswith("test_") or file.stem.endswith("_test")


def _tested_stem(test_file: Path) -> str:
    return test_file.stem.removeprefix("test_").removesuffix("_test")


def _dependents(root: Path, sources: list[Path], modified: set[Path]) -> set[Path]:
    """Arquivos modificados mais todos os que os importam, direta ou
    indiretamente."""
    by_module = defaultdict(set)
    for file in sources:
        for name in _module_names(root, file):
            by_module[name].add(file)

    importers = defaultdict(set)  # arquivo -> arquivos que o importam
    for file in sources:
        for imported in _imports(root, file):
            parts = imported.split(".")
            for i in range(len(parts), 0, -1):
                for target in by_module.get(".".join(parts[:i]), ()):
                    importers[target].add(file)

    affected, pending = set(modified), list(modified)
    while pending:
        for file in importers[pending.pop()] - affected:
            affected.add(file)
            pending.append(file)
    return affected


def _module_names(root: Path, file: Path) -> set[str]:
    """Nomes pelos quais o arquivo pode ser importado."""
    parts = list(file.relative_to(root).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return {".".join(parts[i:]) for i in range(len(parts))}


def _imports(root: Path, file: Path) -> set[str]:
    try:
        tree = ast.parse(file.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return set()

    package = list(file.relative_to(root).parent.parts)
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parent = package[: len(package) - node.level + 1]
                base = ".".join([*parent, base] if base else parent)
            if base:
                names.add(base)
            names.update(f"{base}.{alias.name}".strip(".") for alias in node.names)
    return names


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

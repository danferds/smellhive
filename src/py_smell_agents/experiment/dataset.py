"""Subcomando dataset: as ocorrências de um projeto que os testes executam,
gravadas em dataset/dataset.csv com o que a execução e a reprodução do
experimento precisam."""

import ast
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import warnings
from collections import Counter, defaultdict
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from coverage.numbits import numbits_to_nums

from py_smell_agents.analysis.smell_detector import detect_occurrences
from py_smell_agents.experiment.selection import Project, head_commit
from py_smell_agents.experiment.tables import read_csv, write_csv
from py_smell_agents.project_index import TestIndex, is_test_file
from py_smell_agents.transformation.targeted_test_runner import project_env

COLUMNS = (
    "projeto",
    "repositorio",
    "commit",
    "python",
    "instalacao",
    "arquivo",
    "testes",
    "testes_que_passam",
    "cobertura_arquivo",
    "occurrence_id",
    "tipo",
    "classe",
    "funcao",
    "linha_inicio",
    "linha_fim",
    "descricao",
    "amostra",
)
TEST_DIRS = {"tests", "test", "testing"}
PLUGIN = Path(__file__).with_name("coverage_contexts.py")
PLUGIN_MODULE = "_py_smell_coverage_contexts"
TIMEOUT = 3600
COVERAGE_SCHEMA = 7
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
PROBE = """\
import json, platform
from importlib.metadata import PackageNotFoundError, version

def installed(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return None

tools = {n: installed(n) for n in ("coverage", "pytest", "pytest-cov", "pytest-xdist")}
print(json.dumps({"python": platform.python_version(), **tools}))
"""


def build_dataset(
    project: Project, installation: str, log: Callable[[str], None] = print
) -> list[dict]:
    """As linhas do projeto no dataset, uma por ocorrência coberta."""
    repo = project.repo
    tools = environment(project.python, log)
    index = _quietly(TestIndex, repo)
    related = {
        file: set(tests)
        for file in index.sources
        if is_source(file.relative_to(repo)) and (tests := index.related([file]))
    }
    test_files = sorted({t for tests in related.values() for t in tests})
    log(
        f"{project.name}: {len(related)} arquivos de código com testes relacionados, "
        f"{len(test_files)} arquivos de teste; coverage {tools['coverage']}, pytest "
        f"{tools['pytest']}, Python {tools['python']} ({project.environment})"
    )
    coverage = run_coverage(repo, test_files, project.python, tools)
    log(
        f"{project.name}: {len(coverage.passed)} de {len(coverage.tests)} testes "
        "passam no commit"
    )

    base = {
        "projeto": project.name,
        "repositorio": origin_url(repo),
        "commit": head_commit(repo),
        "python": tools["python"],
        "instalacao": installation,
    }
    rows, detected, covered = [], Counter(), Counter()
    for file, tests in related.items():
        rel = file.relative_to(repo).as_posix()
        try:
            occurrences = detect_occurrences(repo, rel)
            tree = _quietly(ast.parse, file.read_text(encoding="utf-8"))
        except Exception as e:
            log(f"{project.name}/{rel}: ficou de fora ({e})")
            continue
        detected.update(o.smell_type for o in occurrences)
        passing = {t for t, path in coverage.passed.items() if path in tests}
        if not passing:
            continue
        executed = coverage.executed(file, passing)
        statements = coverage.statements.get(file, set())
        info = {
            **base,
            "arquivo": rel,
            "testes": len(tests),
            "testes_que_passam": len(passing),
            "cobertura_arquivo": _percent(executed & statements, statements),
        }
        for o in occurrences:
            if occurrence_covered(tree, o.line_start, executed):
                covered[o.smell_type] += 1
                rows.append(
                    {
                        **info,
                        "occurrence_id": o.occurrence_id,
                        "tipo": o.smell_type,
                        "classe": o.class_name,
                        "funcao": o.function_name,
                        "linha_inicio": o.line_start,
                        "linha_fim": o.line_end,
                        "descricao": o.details,
                    }
                )
    files = len({r["arquivo"] for r in rows})
    log(
        f"{project.name}: {len(rows)} ocorrências cobertas em {files} arquivos, de "
        f"{detected.total()} nos arquivos com testes relacionados"
    )
    for smell, n in detected.most_common():
        log(f"  {smell}: {covered[smell]} de {n}")
    return rows


def write_dataset(path: str | Path, project: str, rows: list[dict]) -> Path:
    path = Path(path)
    kept = (
        [r for r in read_csv(path, COLUMNS) if r["projeto"] != project]
        if path.is_file()
        else []
    )
    every = [{**r, "amostra": ""} for r in [*kept, *rows]]
    return write_csv(path, COLUMNS, sorted(every, key=_order))


@dataclass(frozen=True)
class CoverageByTest:
    tests: dict[str, Path]
    passed: dict[str, Path]
    statements: dict[Path, set[int]]
    contexts: dict[Path, dict[str, bytes]]

    def executed(self, file: Path, tests: set[str]) -> set[int]:
        """Linhas do arquivo que rodaram nesses testes ou na importação."""
        allowed = tests | {""}
        return {
            line
            for context, numbits in self.contexts.get(file, {}).items()
            if context in allowed
            for line in numbits_to_nums(numbits)
        }


def run_coverage(
    root: Path,
    test_files: list[Path],
    python: str,
    tools: dict,
    timeout: int = TIMEOUT,
) -> CoverageByTest:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copyfile(PLUGIN, tmp / f"{PLUGIN_MODULE}.py")
        rcfile = tmp / "coveragerc"

        rcfile.write_text(
            "[run]\ncore = ctrace\n[report]\nignore_errors = true\n", encoding="utf-8"
        )
        results, report = tmp / "testes.json", tmp / "coverage.json"
        env = project_env(root, python)
        paths = [env.get("PYTHONPATH"), str(tmp)]
        env["PYTHONPATH"] = os.pathsep.join(p for p in paths if p)
        env |= {
            "COVERAGE_FILE": str(tmp / "coverage.db"),
            "COVERAGE_CORE": "ctrace",
            "PY_SMELL_TEST_RESULTS": str(results),
        }
        coverage = [python, "-m", "coverage"]
        pytest = [
            "-m",
            "pytest",
            *map(str, test_files),
            "-q",
            "--continue-on-collection-errors",
            "--maxfail=0",
            "-p",
            "no:cacheprovider",
            "-p",
            PLUGIN_MODULE,
        ]
        if tools.get("pytest-cov"):
            pytest.append("--no-cov")
        if tools.get("pytest-xdist"):
            pytest += ["-n", "0"]
        output = _run(
            [*coverage, "run", f"--rcfile={rcfile}", *pytest], root, env, timeout
        )
        if not results.is_file():
            raise RuntimeError(
                f"Os testes não rodaram com o coverage:\n{output[-2000:]}"
            )
        json_report = [*coverage, "json", f"--rcfile={rcfile}"]
        output = _run([*json_report, "-o", str(report)], root, env, timeout)
        if not report.is_file():
            raise RuntimeError(f"O coverage não gerou o relatório:\n{output[-2000:]}")
        tests = json.loads(results.read_text(encoding="utf-8"))
        files = json.loads(report.read_text(encoding="utf-8"))["files"]
        contexts = _lines_by_context(tmp / "coverage.db")

    statements = {
        (root / name).resolve(): set(data["executed_lines"])
        | set(data["missing_lines"])
        for name, data in files.items()
    }
    by_test = {nodeid: Path(t["file"]).resolve() for nodeid, t in tests.items()}
    passed = {nodeid: by_test[nodeid] for nodeid, t in tests.items() if t["passed"]}
    labels = {label for lines in contexts.values() for label in lines}
    if passed and not labels - {""}:
        raise RuntimeError(
            "O coverage não separou as linhas por teste; confira a versão dele no "
            "ambiente do projeto."
        )
    return CoverageByTest(by_test, passed, statements, contexts)


def _lines_by_context(db: Path) -> dict[Path, dict[str, bytes]]:
    with closing(sqlite3.connect(db)) as con:
        (version,) = con.execute("select version from coverage_schema").fetchone()
        if version != COVERAGE_SCHEMA:
            raise RuntimeError(
                f"Banco do coverage com o esquema {version}; o dataset lê o "
                f"{COVERAGE_SCHEMA}, do coverage 5 em diante."
            )
        names = dict(con.execute("select id, context from context"))
        paths = {
            i: Path(p).resolve() for i, p in con.execute("select id, path from file")
        }
        contexts: dict[Path, dict[str, bytes]] = defaultdict(dict)
        rows = con.execute("select file_id, context_id, numbits from line_bits")
        for file_id, context_id, numbits in rows:
            contexts[paths[file_id]][names[context_id]] = numbits
    return dict(contexts)


def occurrence_covered(tree: ast.Module, line: int | None, executed: set[int]) -> bool:
    if not line:
        return False
    handler = _innermost(tree, line, ast.ExceptHandler)
    if handler is not None and handler.lineno == line:
        return _ran(handler.body, executed)
    node = _innermost(tree, line, ast.stmt)
    if node is None:
        return False
    if isinstance(node, FUNCTIONS) and line < node.body[0].lineno:
        return _ran(node.body, executed)
    return node.lineno in executed


def environment(python: str, log: Callable[[str], None] = print) -> dict:
    tools = _probe(python)
    if _usable(tools["coverage"]):
        return tools
    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError(
            "O ambiente do projeto não tem o coverage 5 ou mais novo, e o uv, que o "
            "instalaria, não está no PATH."
        )
    proc = subprocess.run(
        [uv, "pip", "install", "-q", "--python", python, "coverage"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"O uv não instalou o coverage: {proc.stderr[-500:]}")
    tools = _probe(python)
    log(f"coverage {tools['coverage']} instalado no ambiente do projeto")
    return tools


def origin_url(repo: Path) -> str:
    proc = subprocess.run(
        ["git", "remote", "get-url", "origin"], cwd=repo, capture_output=True, text=True
    )
    if proc.returncode != 0:
        return ""
    return re.sub(r"(?<=//)[^/@]+@", "", proc.stdout.strip())


def is_source(rel: Path) -> bool:
    return not (
        is_test_file(rel) or rel.name == "conftest.py" or TEST_DIRS & set(rel.parts)
    )


def _quietly(function: Callable, *args):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        return function(*args)


def _probe(python: str) -> dict:
    proc = subprocess.run(
        [python, "-c", PROBE], capture_output=True, text=True, check=True
    )
    return json.loads(proc.stdout)


def _usable(version: str | None) -> bool:
    return bool(version) and int(version.split(".")[0]) >= 5


def _run(cmd: list, cwd: Path, env: dict, timeout: int) -> str:
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Os testes passaram de {timeout} s.") from None
    return proc.stdout + proc.stderr


def _innermost(tree: ast.AST, line: int, kind: type) -> ast.AST | None:
    found = None
    for node in ast.walk(tree):
        if isinstance(node, kind) and _start(node) <= line <= node.end_lineno:
            if found is None or _start(node) >= _start(found):
                found = node
    return found


def _start(node: ast.AST) -> int:
    return min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", ()))])


def _ran(body: list[ast.stmt], executed: set[int]) -> bool:
    return any(
        n.lineno in executed
        for stmt in body
        for n in ast.walk(stmt)
        if isinstance(n, ast.stmt)
    )


def _percent(part: set, whole: set) -> float:
    return round(100 * len(part) / len(whole), 1) if whole else 0.0


def _order(row: dict) -> tuple:
    return (
        row["projeto"],
        row["arquivo"],
        int(row["linha_inicio"] or 0),
        row["occurrence_id"],
    )

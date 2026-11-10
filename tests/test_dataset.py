import ast
import platform
import subprocess
import sys

import pytest
from conftest import git, git_commit
from helpers import SERVICE

from py_smell_agents.analysis.smell_detector import dpy_path
from py_smell_agents.experiment import cli, dataset
from py_smell_agents.experiment.cli import main
from py_smell_agents.experiment.dataset import (
    COLUMNS,
    environment,
    occurrence_covered,
    run_coverage,
    write_dataset,
)
from py_smell_agents.experiment.selection import head_commit
from py_smell_agents.experiment.tables import read_csv, write_csv

TEN = "Magic number:shipping_cost:32:10"
FEES = (
    "\n\ndef legacy_fee(value):\n    return value * 3.7\n"
    "\n\ndef rounding_fee(value):\n    return value * 1.9\n"
)
FAILING = "tests/test_fees.py::test_rounding_fee"
SOURCE = '''\
import functools


@functools.cache
def cached(x):
    """Doc."""
    return x * 3.5


def parse(text):
    try:
        return int(text)
    except ValueError:
        pass


def never():
    return 7.5
'''

needs_dpy = pytest.mark.skipif(not dpy_path().exists(), reason="DPy não instalado")


def add_fees(repo):
    """Uma função que nenhum teste chama e outra que só um teste que falha chama."""
    with (repo / SERVICE).open("a", encoding="utf-8") as f:
        f.write(FEES)
    (repo / "tests" / "test_fees.py").write_text(
        "from orders.service import rounding_fee\n\n\n"
        "def test_rounding_fee():\n    assert rounding_fee(1) == 0\n",
        "utf-8",
    )


def line_of(repo, text):
    return (repo / SERVICE).read_text("utf-8").splitlines().index(text) + 1


def test_occurrence_is_covered_when_its_statement_or_body_runs():
    tree = ast.parse(SOURCE)
    executed = {1, 4, 5, 7, 10, 11, 12, 17}

    assert occurrence_covered(tree, 7, executed)
    assert occurrence_covered(tree, 4, executed)  # decorador da função chamada
    assert occurrence_covered(tree, 5, executed)  # assinatura: vale o corpo
    assert not occurrence_covered(tree, 17, executed)
    assert not occurrence_covered(tree, 18, executed)
    assert not occurrence_covered(tree, 13, executed)  # except que nunca rodou
    assert occurrence_covered(tree, 13, executed | {14})
    assert not occurrence_covered(tree, None, executed)


def test_coverage_separates_the_lines_by_test(smelly_repo):
    add_fees(smelly_repo)
    repo = smelly_repo.resolve()
    tests = [repo / "tests" / "test_fees.py", repo / "tests" / "test_service.py"]
    result = run_coverage(repo, tests, sys.executable, environment(sys.executable))

    assert FAILING in result.tests and FAILING not in result.passed
    assert len(result.passed) == 16
    service = repo / SERVICE
    rounding = line_of(repo, "    return value * 1.9")
    assert rounding in result.executed(service, {FAILING})
    assert rounding not in result.executed(service, set(result.passed))
    shipping = {"tests/test_service.py::test_shipping_cost[2-15.0]"}
    assert 32 in result.executed(service, shipping)
    assert 32 not in result.executed(service, set())
    imported = line_of(repo, "def rounding_fee(value):")
    assert imported in result.executed(service, set())  # roda na importação
    assert line_of(repo, "    return value * 3.7") in result.statements[service]


@needs_dpy
def test_dataset_keeps_the_occurrences_that_passing_related_tests_run(
    smelly_repo, tmp_path, monkeypatch
):
    add_fees(smelly_repo)
    remote = "https://user:token@example.com/repo.git"
    git(smelly_repo, "remote", "add", "origin", remote)
    git_commit(smelly_repo, "taxas")
    path = tmp_path / "dataset" / "dataset.csv"
    other = {"projeto": "outro", "arquivo": "a.py", "occurrence_id": "x"}
    write_csv(path, COLUMNS, [other])
    monkeypatch.setattr(cli, "DATASET", path)

    with pytest.raises(SystemExit) as finished:
        main(
            [
                "dataset",
                "--projeto",
                "repo",
                "--projetos",
                str(smelly_repo.parent),
                "--instalacao",
                "uv pip install -e .",
                "--saida",
                str(tmp_path / "saida"),
            ]
        )
    assert finished.value.code == 0

    rows = read_csv(path, COLUMNS)
    assert rows[0]["projeto"] == "outro"
    ours = [r for r in rows if r["projeto"] == "repo"]
    functions = {r["funcao"] for r in ours}
    assert "shipping_cost" in functions
    assert not {"legacy_fee", "rounding_fee"} & functions
    ten = next(r for r in ours if r["occurrence_id"] == TEN)
    assert ten["arquivo"] == SERVICE and ten["tipo"] == "Magic number"
    assert (ten["testes"], ten["testes_que_passam"]) == ("3", "18")
    assert 90 < float(ten["cobertura_arquivo"]) < 100
    assert ten["commit"] == head_commit(smelly_repo)
    assert ten["repositorio"] == "https://example.com/repo.git"
    assert ten["instalacao"] == "uv pip install -e ."
    assert ten["python"] == platform.python_version()

    log = (tmp_path / "saida" / "log" / "dataset-repo.log").read_text("utf-8")
    assert "18 de 19 testes passam no commit" in log
    assert "13 ocorrências cobertas em 2 arquivos, de 15" in log
    assert "Magic number: 2 de 4" in log


def test_dataset_of_a_project_replaces_only_its_rows(tmp_path):
    path = tmp_path / "dataset.csv"

    def row(project, file, line, occurrence):
        return {
            "projeto": project,
            "arquivo": file,
            "linha_inicio": line,
            "occurrence_id": occurrence,
        }

    write_dataset(path, "b", [row("b", "x.py", 10, "B1")])
    a = [
        row("a", "z.py", 3, "A2"),
        row("a", "z.py", 20, "A3"),
        row("a", "y.py", 1, "A1"),
    ]
    write_dataset(path, "a", a)
    write_dataset(path, "b", [row("b", "x.py", 2, "B2")])
    rows = read_csv(path, COLUMNS)
    assert [r["occurrence_id"] for r in rows] == ["A1", "A2", "A3", "B2"]


def test_writing_a_project_undoes_the_sample(tmp_path):
    path = tmp_path / "dataset.csv"
    sampled = {"projeto": "a", "arquivo": "y.py", "occurrence_id": "A1", "amostra": 1}
    write_csv(path, COLUMNS, [sampled])
    new = {"projeto": "b", "arquivo": "x.py", "linha_inicio": 2, "occurrence_id": "B1"}
    write_dataset(path, "b", [new])
    assert [r["amostra"] for r in read_csv(path, COLUMNS)] == ["", ""]


@pytest.mark.parametrize("found", [None, "4.5.4"])
def test_coverage_is_installed_in_the_project_environment(found, monkeypatch):
    probes = iter([{"coverage": found}, {"coverage": "7.17.2"}])
    monkeypatch.setattr(dataset, "_probe", lambda python: next(probes))
    monkeypatch.setattr(dataset.shutil, "which", lambda name: "/bin/uv")
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(dataset.subprocess, "run", run)
    log = []
    assert environment("/p/.venv/bin/python", log.append) == {"coverage": "7.17.2"}
    install = ["/bin/uv", "pip", "install", "-q", "--python", "/p/.venv/bin/python"]
    assert calls == [[*install, "coverage"]]
    assert log == ["coverage 7.17.2 instalado no ambiente do projeto"]

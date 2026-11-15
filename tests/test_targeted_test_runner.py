import json
import shutil
import subprocess
import sys
import sysconfig
import venv
from pathlib import Path

import pytest
from conftest import git, git_commit

from py_smell_agents.project_index import find_related_tests
from py_smell_agents.transformation import targeted_test_runner
from py_smell_agents.transformation.targeted_test_runner import (
    baseline_problem,
    broken_tests,
    run_tests,
    uncollected,
)

FIXTURE = Path(__file__).parent / "fixtures" / "sample_project"


@pytest.fixture
def project(tmp_path):
    return Path(shutil.copytree(FIXTURE, tmp_path / "sample_project"))


def test_safe_refactoring_breaks_nothing(project):
    tests = find_related_tests(project, ["shop/pricing.py"])
    before = run_tests(project, tests)

    (project / "shop" / "pricing.py").write_text(
        "def total(prices, discount=0):\n"
        "    subtotal = sum(prices)\n"
        "    return subtotal * (1 - discount)\n"
    )
    after = run_tests(project, tests)

    assert before.outcomes["tests.test_pricing::test_known_bug"] == "failed"
    assert not after.passed
    assert broken_tests(before, after) == []


def test_tests_do_not_see_the_api_keys(project, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "segredo")
    monkeypatch.setenv("LANGSMITH_API_KEY", "segredo")
    (project / "tests" / "test_env.py").write_text(
        "import os\n\n\n"
        "def test_no_keys():\n"
        '    assert "LLM_API_KEY" not in os.environ\n'
        '    assert "LANGSMITH_API_KEY" not in os.environ\n'
    )
    assert run_tests(project, ["tests/test_env.py"]).passed


def test_tests_import_the_code_of_the_working_copy(tmp_path, monkeypatch):
    # como uma instalação editável (pip install -e .) apontando para o original
    for name, value in (("original", 1), ("copia", 2)):
        package = tmp_path / name / "src" / "calc"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(f"VALUE = {value}\n")
    copy = tmp_path / "copia"
    (copy / "tests").mkdir()
    (copy / "tests" / "test_calc.py").write_text(
        "from calc import VALUE\n\n\ndef test_value():\n    assert VALUE == 2\n"
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "original" / "src"))
    assert run_tests(copy, ["tests/test_calc.py"]).passed


def test_tests_import_the_working_copy_of_each_package_of_a_monorepo(tmp_path):
    repo = tmp_path / "repo"
    package = repo / "packages" / "calc" / "src" / "calc"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("VALUE = 1\n")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_calc.py").write_text(
        "from calc import VALUE\n\n\ndef test_value():\n    assert VALUE == 2\n"
    )
    git(repo, "init", "-q")
    git_commit(repo, "inicial")
    copy = tmp_path / "copia"
    git(repo, "worktree", "add", "-q", str(copy))
    (copy / "packages" / "calc" / "src" / "calc" / "__init__.py").write_text(
        "VALUE = 2\n"
    )
    # ambiente com a instalação editável apontando para o repositório original
    venv.create(tmp_path / "venv", with_pip=False)
    scripts = "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    python = tmp_path / "venv" / scripts
    site_dir = subprocess.run(
        [python, "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    (Path(site_dir) / "deps.pth").write_text(
        "\n".join(
            dict.fromkeys(sysconfig.get_paths()[k] for k in ("purelib", "platlib"))
        )
    )
    (Path(site_dir) / "calc.pth").write_text(str(package.parent) + "\n")

    assert run_tests(copy, ["tests/test_calc.py"], str(python)).passed
    assert not run_tests(repo, ["tests/test_calc.py"], str(python)).passed


def test_breaking_refactoring_is_detected(project):
    tests = find_related_tests(project, ["shop/pricing.py"])
    before = run_tests(project, tests)

    (project / "shop" / "pricing.py").write_text(
        "def total(prices, discount=0):\n    return sum(prices)\n"
    )
    after = run_tests(project, tests)

    assert broken_tests(before, after) == [
        "tests.test_pricing::test_total_with_discount"
    ]
    assert "test_total_with_discount" in after.output


def test_import_error_breaks_all_tests(project):
    tests = find_related_tests(project, ["shop/pricing.py"])
    before = run_tests(project, tests)

    (project / "shop" / "pricing.py").write_text("def total(prices:\n")
    after = run_tests(project, tests)

    assert broken_tests(before, after) == [
        "tests.test_pricing::test_total",
        "tests.test_pricing::test_total_with_discount",
        "tests.test_stock::test_stock_value",
    ]


def test_no_related_tests(project):
    (project / "shop" / "orphan.py").write_text("X = 1\n")
    tests = find_related_tests(project, ["shop/orphan.py"])
    assert tests == []
    assert run_tests(project, tests).exit_code == 5


def write_test(project, name, body):
    (project / "tests" / name).write_text(body)
    return Path("tests") / name


def test_unstable_tests_of_the_project_are_left_out(tmp_path, monkeypatch):
    repo = Path(shutil.copytree(FIXTURE, tmp_path / "loja"))
    body = "def test_flaky():\n    assert False\n\n\ndef test_stable():\n    pass\n"
    flaky = write_test(repo, "test_flaky.py", body)
    git(repo, "init", "-q")
    git_commit(repo, "inicial")
    worktree = tmp_path / "copia"
    git(repo, "worktree", "add", "-q", "--detach", str(worktree))
    listed = tmp_path / "instaveis.json"
    listed.write_text(
        json.dumps(
            {
                "loja": {"tests/test_flaky.py::test_flaky": "motivo"},
                "outro": {"tests/test_flaky.py::test_stable": "motivo"},
            }
        )
    )
    monkeypatch.setattr(targeted_test_runner, "UNSTABLE_TESTS", listed)

    for root in (repo, worktree):
        run = run_tests(root, [flaky])
        assert run.outcomes == {"tests.test_flaky::test_stable": "passed"}


def test_baseline_problem_when_no_related_test_passes(project):
    broken = write_test(project, "test_broken.py", "import modulo_inexistente\n")
    failing = write_test(
        project,
        "test_failing.py",
        "def test_a():\n    assert False\n\n\ndef test_b():\n    assert False\n",
    )

    none = baseline_problem("shop/orphan.py", run_tests(project, []))
    not_running = run_tests(project, [broken])
    all_failing = run_tests(project, [failing])

    assert none.startswith("Nenhum teste relacionado a shop/orphan.py")
    assert baseline_problem("shop/pricing.py", not_running) == (
        "Os testes relacionados não rodam antes da refatoração (ModuleNotFoundError: "
        "No module named 'modulo_inexistente'). Configure o ambiente virtual do "
        "projeto, com as dependências e o pytest."
    )
    assert uncollected(not_running) == ["tests.test_broken"]
    assert baseline_problem("shop/pricing.py", all_failing).startswith(
        "Nenhum dos 2 testes relacionados passa antes da refatoração"
    )


def test_tests_that_pass_validate_even_with_a_module_that_does_not_run(project):
    broken = write_test(project, "test_broken.py", "import modulo_inexistente\n")
    tests = [*find_related_tests(project, ["shop/pricing.py"]), broken]

    run = run_tests(project, tests)

    assert baseline_problem("shop/pricing.py", run) is None
    assert uncollected(run) == ["tests.test_broken"]
    assert run.outcomes["tests.test_pricing::test_total"] == "passed"


def test_module_that_stops_importing_breaks_its_tests_only(project):
    write_test(project, "test_other.py", "def test_other():\n    assert True\n")
    tests = [*find_related_tests(project, ["shop/pricing.py"]), "tests/test_other.py"]
    before = run_tests(project, tests)

    (project / "shop" / "pricing.py").write_text("def total(prices:\n")
    after = run_tests(project, tests)

    assert after.outcomes["tests.test_other::test_other"] == "passed"
    assert "tests.test_pricing::test_total" in broken_tests(before, after)


def test_all_tests_run_even_if_the_project_stops_at_the_first_failure(project):
    (project / "pytest.ini").write_text("[pytest]\naddopts = --maxfail=1\n")
    failing = write_test(
        project,
        "test_failing.py",
        "def test_a():\n    assert False\n\n\ndef test_b():\n    assert True\n",
    )
    run = run_tests(project, [failing])
    assert run.outcomes == {
        "tests.test_failing::test_a": "failed",
        "tests.test_failing::test_b": "passed",
    }


def test_smelly_project_service_selects_its_tests_and_passes():
    project = FIXTURE.parent / "smelly_project"
    selected = find_related_tests(project, ["orders/service.py"])
    names = sorted(f.name for f in selected)
    assert names == ["test_checkout.py", "test_service.py"]
    assert run_tests(project, selected).passed

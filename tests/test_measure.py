import subprocess
import sys

import pandas as pd
import pytest
from conftest import git, git_commit
from helpers import BASE_CONSTANT, FAKE_OPENCODE, MAGIC_FIX, SERVICE, refactoring

from smellhive import refactor_supervisor
from smellhive.agents.base import AgentResponse
from smellhive.analysis.smell_detector import dpy_path
from smellhive.experiment.analysis import analyze
from smellhive.experiment.measure import (
    measure_experiment,
    measured_files,
    measured_scope,
)
from smellhive.experiment.multiagent import run_multiagent
from smellhive.experiment.opencode import run_opencode
from smellhive.experiment.selection import Target
from smellhive.experiment.tables import read_csv

needs_dpy = pytest.mark.skipif(not dpy_path().exists(), reason="DPy not installed")

TEN = "Magic number:shipping_cost:32:10"
RATE = "Magic number:shipping_cost:32:2.5"
FIXES = {
    TEN: refactoring(BASE_CONSTANT, MAGIC_FIX),
    RATE: refactoring(  # after the fix of the 10, line 32 became line 33
        (SERVICE, "CENTS = 2\n", "CENTS = 2\nSHIPPING_RATE = 2.5\n"),
        (
            SERVICE,
            "weight * 2.5 + BASE_SHIPPING",
            "weight * SHIPPING_RATE + BASE_SHIPPING",
        ),
    ),
}


class FixingAgent:
    def refactor(self, request):
        return AgentResponse(output=FIXES[request.occurrence.occurrence_id])


def head(repo):
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True
    ).stdout.strip()


def test_measured_files_are_the_target_and_other_changed_code(smelly_repo):
    base = head(smelly_repo)
    (smelly_repo / "orders" / "models.py").write_text("X = 1\n", "utf-8")
    (smelly_repo / "orders" / "new.py").write_text("Y = 2\n", "utf-8")
    (smelly_repo / "tests" / "test_service.py").write_text("Z = 3\n", "utf-8")
    (smelly_repo / "notes.txt").write_text("text\n", "utf-8")
    git_commit(smelly_repo, "changes")
    assert measured_files(smelly_repo, base, head(smelly_repo), SERVICE) == [
        SERVICE,
        "orders/models.py",
        "orders/new.py",
    ]


def test_packages_installed_in_the_repo_are_not_measured(smelly_repo):
    base = head(smelly_repo)
    (smelly_repo / "orders" / "helpers.py").write_text("X = 1\n", "utf-8")
    # what pip install --target=<repo> leaves at the root
    for name in ("PIL/__init__.py", "PIL/Image.py", "six.py"):
        (smelly_repo / name).parent.mkdir(exist_ok=True)
        (smelly_repo / name).write_text("Y = 2\n", "utf-8")
    info = smelly_repo / "pillow-13.0.0.dist-info"
    info.mkdir()
    (info / "RECORD").write_text(
        "PIL/__init__.py,sha256=a,10\nPIL/Image.py,sha256=b,20\n"
        "pillow-13.0.0.dist-info/RECORD,,\n",
        "utf-8",
    )
    (smelly_repo / "six-1.17.0.dist-info").mkdir()
    (smelly_repo / "six-1.17.0.dist-info" / "RECORD").write_text(
        "six.py,sha256=c,30\n", "utf-8"
    )
    git_commit(smelly_repo, "refactoring and installed packages")
    assert measured_files(smelly_repo, base, head(smelly_repo), SERVICE) == [
        SERVICE,
        "orders/helpers.py",
    ]


def test_all_runs_of_a_file_are_measured_on_the_same_files(smelly_repo):
    base = head(smelly_repo)

    def run(branch, files, valid=True):
        git(smelly_repo, "checkout", "-q", "-b", branch, base)
        for name in files:
            (smelly_repo / name).write_text("X = 1\n", "utf-8")
        git_commit(smelly_repo, branch)
        return {"branch": branch, "base_commit": base, "final_valid": valid}

    runs = [
        run("a", [SERVICE, "orders/models.py"]),
        run("b", [SERVICE]),
        run("c", [SERVICE, "orders/extra.py"], valid=False),  # left out of the scope
    ]
    assert measured_scope(smelly_repo, SERVICE, runs) == [SERVICE, "orders/models.py"]


@needs_dpy
def test_multiagent_runs_become_the_raw_csvs(smelly_repo, tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "scripted")
    monkeypatch.setattr(refactor_supervisor, "make_agent", lambda *a: FixingAgent())
    output = tmp_path / "output"
    target = Target(smelly_repo.name, SERVICE, (TEN, RATE))
    assert run_multiagent([target], smelly_repo.parent, output, 2, log=print) == 0
    git(
        smelly_repo, "checkout", "-q", "-b", "other"
    )  # measure does not use the checkout

    log = []
    paths = measure_experiment([target], smelly_repo.parent, output, log=log.append)
    assert [p.name for p in paths] == ["occurrences.csv", "metrics.csv", "smells.csv"]
    rq1, rq2, smells = (read_csv(p) for p in paths)
    assert log == [f"opencode {smelly_repo.name}/{SERVICE}: no runs"]

    assert [(r["run"], r["occurrence_id"], r["success"]) for r in rq1] == [
        ("1", TEN, "1"),
        ("1", RATE, "1"),
        ("2", TEN, "1"),
        ("2", RATE, "1"),
    ]
    assert {r["smell_removed_final"] for r in rq1} == {"1"}
    assert {r["attempts"] for r in rq1} == {"1"}

    first = rq2[0]
    assert (first["condition"], first["measured_files"]) == ("multiagent", SERVICE)
    assert first["compiles_and_passes_tests"] == "1"
    assert float(first["duration_s"]) > 0
    assert (first["input_tokens"], first["output_tokens"]) == ("0", "0")
    assert first["base_commit"] != first["final_commit"]
    assert float(first["cc_after"]) == float(first["cc_before"])
    assert int(first["loc_after"]) == int(first["loc_before"]) + 2

    magic = [r for r in smells if r["smell_type"] == "Magic number"]
    assert [(int(r["before"]) - int(r["after"])) for r in magic] == [2, 2]
    assert len(smells) == 2 * 11


@needs_dpy
def test_both_conditions_reach_the_rq3_results(smelly_repo, tmp_path, monkeypatch):
    """The multi-agent system resolves both occurrences; the fake OpenCode, only the
    10."""
    monkeypatch.setenv("LLM_MODEL", "scripted")
    monkeypatch.setattr(refactor_supervisor, "make_agent", lambda *a: FixingAgent())
    fake = tmp_path / "fake_opencode.py"
    fake.write_text(FAKE_OPENCODE, "utf-8")
    monkeypatch.setenv("FAKE_OPENCODE_LOG", str(tmp_path / "fake.json"))
    monkeypatch.setenv("FAKE_OPENCODE_MODE", "fix")
    output = tmp_path / "output"
    target = Target(smelly_repo.name, SERVICE, (TEN, RATE))

    def quiet(_):
        return None

    assert run_multiagent([target], smelly_repo.parent, output, 2, log=quiet) == 0
    opencode = [sys.executable, str(fake)]
    assert (
        run_opencode(
            [target],
            smelly_repo.parent,
            output,
            "openrouter/x",
            repetitions=2,
            command=opencode,
            export_session=False,
            log=quiet,
        )
        == 0
    )

    # summary from before base_commit existed: the starting commit comes from git
    old = target.runs_dir(output, "multiagent") / "summary_run-2.json"
    old.write_text(old.read_text("utf-8").replace('"base_commit"', '"x"'), "utf-8")

    paths = measure_experiment([target], smelly_repo.parent, output, log=quiet)
    rq1, rq2, _ = (read_csv(p) for p in paths)
    rows = [r for r in rq1 if r["condition"] == "opencode"]
    assert [(r["run"], r["occurrence_id"], r["success"]) for r in rows] == [
        ("1", TEN, "1"),
        ("1", RATE, "0"),
        ("2", TEN, "1"),
        ("2", RATE, "0"),
    ]
    assert all(r["smell_removed_final"] == r["success"] for r in rows)
    assert {r["condition"]: r["compiles_and_passes_tests"] for r in rq2} == {
        "multiagent": "1",
        "opencode": "1",
    }
    assert len({r["base_commit"] for r in rq2}) == 1
    opencode_run = next(r for r in rq2 if r["condition"] == "opencode")
    assert opencode_run["input_tokens"] == ""  # session not exported in the test

    results = {p.stem: pd.read_csv(p) for p in analyze(output, k=2)}
    success = results["rq3_success"].query("smell_type == 'all'").set_index("metric")
    assert success.loc["pass@1", "multiagent"] == 1.0
    assert success.loc["pass@1", "opencode"] == 0.5
    quality = results["rq3_quality"].set_index("metric")
    assert quality.loc["loc", "files"] == 1
    assert quality.loc["loc", "multiagent_mean"] == 2
    assert quality.loc["loc", "opencode_mean"] == 1

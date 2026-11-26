import json
import sys

import pytest
from helpers import BASE_CONSTANT, MAGIC_FIX, SERVICE, refactoring

from smellhive import refactor_supervisor
from smellhive.agents.base import AgentResponse
from smellhive.analysis.smell_detector import dpy_path
from smellhive.contracts import RunSummary
from smellhive.experiment import cli
from smellhive.experiment.cli import main
from smellhive.experiment.multiagent import run_multiagent
from smellhive.experiment.selection import (
    Target,
    completed_runs,
    dataset_projects,
    head_commit,
    open_project,
    read_dataset,
)

TEN = "Magic number:shipping_cost:32:10"
RATE = "Magic number:shipping_cost:32:2.5"


def test_dataset_groups_the_sampled_occurrences_of_the_project_by_file(tmp_path):
    path = tmp_path / "dataset.csv"
    path.write_text(
        "﻿project;commit;file;occurrence_id;smell_type;sampled\n"
        f"repo;abc;orders\\service.py;{TEN};Magic number;1\n"
        f"repo;abc;orders/service.py;{RATE};Magic number;1\n"
        f"hotel;def;hotel/pricing.py;{TEN};Magic number;1\n"
        f"repo;abc;orders/service.py;{TEN};Magic number;1\n"
        "repo;abc;orders/models.py;Long identifier:x:3;Long identifier;1\n"
        "repo;abc;orders/models.py;Long identifier:y:9;Long identifier;0\n"
        "other;ghi;a.py;Long identifier:z:1;Long identifier;0\n",
        "utf-8",
    )
    assert read_dataset(path, "repo") == [
        Target("repo", SERVICE, (TEN, RATE), "abc"),
        Target("repo", "orders/models.py", ("Long identifier:x:3",), "abc"),
    ]
    assert read_dataset(path, "other") == []
    assert dataset_projects(path) == ["hotel", "repo"]


def test_dataset_without_a_sample_is_rejected(tmp_path):
    path = tmp_path / "dataset.csv"
    path.write_text(
        f"project,commit,file,occurrence_id,sampled\nrepo,abc,{SERVICE},{TEN},\n",
        "utf-8",
    )
    with pytest.raises(ValueError, match="run the sample subcommand"):
        read_dataset(path, "repo")
    with pytest.raises(ValueError, match="run the sample subcommand"):
        dataset_projects(path)


def test_dataset_without_the_columns_is_rejected(tmp_path):
    path = tmp_path / "dataset.csv"
    path.write_text(f"project,file,occurrence_id\nrepo,{SERVICE},{TEN}\n", "utf-8")
    with pytest.raises(ValueError, match="commit"):
        read_dataset(path, "repo")


def test_project_with_two_commits_in_the_dataset_is_rejected(tmp_path):
    path = tmp_path / "dataset.csv"
    path.write_text(
        "project,commit,file,occurrence_id,sampled\n"
        f"repo,abc,{SERVICE},{TEN},1\nrepo,def,{SERVICE},{RATE},1\n",
        "utf-8",
    )
    with pytest.raises(ValueError, match="more than one commit \\(abc, def\\)"):
        read_dataset(path, "repo")


def test_project_must_be_a_clean_git_repository(smelly_repo, tmp_path):
    with pytest.raises(ValueError, match="is not a git repository"):
        open_project(tmp_path, "inexistente")

    project = open_project(smelly_repo.parent, smelly_repo.name)
    assert project.repo == smelly_repo.resolve()
    assert project.python == sys.executable  # no .venv in the project

    head = head_commit(smelly_repo)
    assert open_project(smelly_repo.parent, smelly_repo.name, head).repo == project.repo
    with pytest.raises(ValueError, match="check it out"):
        open_project(smelly_repo.parent, smelly_repo.name, "0" * 40)

    (smelly_repo / SERVICE).write_text("x = 1\n", "utf-8")
    with pytest.raises(ValueError, match="uncommitted changes"):
        open_project(smelly_repo.parent, smelly_repo.name)


def summary(run, status="complete", ids=(TEN,)):
    return RunSummary(
        run_id=f"repo/orders.service/run-{run}",
        target_file=SERVICE,
        branch=f"refactor/orders.service/run-{run}",
        status=status,
        smell_types=["Magic number"],
        occurrence_ids=list(ids),
        model="m",
        temperature=0.0,
    )


def write_summaries(directory, *summaries):
    directory.mkdir(parents=True, exist_ok=True)
    for s in summaries:
        run = s.run_id.rsplit("-", 1)[1]
        (directory / f"summary_run-{run}.json").write_text(s.model_dump_json())


def test_only_complete_runs_over_the_same_occurrences_count(tmp_path):
    write_summaries(
        tmp_path,
        summary(10),
        summary(2),
        summary(3, status="incomplete"),
        summary(4, ids=(TEN, RATE)),
    )
    runs = completed_runs(tmp_path, [TEN])
    assert [r["run_id"] for r in runs] == [
        "repo/orders.service/run-2",
        "repo/orders.service/run-10",
    ]


class FakeRun:
    """Stands in for run_file: returns the requested statuses, in order."""

    def __init__(self, *statuses):
        self.statuses = list(statuses)
        self.calls = []

    def __call__(self, repo, target_file, smell_types, config, occurrence_ids):
        self.calls.append((target_file, occurrence_ids, config.python))
        status = self.statuses.pop(0)
        return summary(len(self.calls), status=status)


def test_runs_until_the_repetitions_are_complete(smelly_repo, tmp_path):
    output = tmp_path / "output"
    target = Target(smelly_repo.name, SERVICE, (TEN,))
    write_summaries(target.runs_dir(output, "multiagent"), summary(1))

    run = FakeRun("complete", "complete")
    log = []
    failures = run_multiagent(
        [target], smelly_repo.parent, output, run=run, log=log.append
    )
    assert failures == 0
    assert run.calls == [(SERVICE, [TEN], sys.executable)] * 2


def test_incomplete_run_stops_that_file_and_is_reported(smelly_repo, tmp_path):
    other = Target(smelly_repo.name, "orders/models.py", ("Long identifier:x:3",))
    targets = [Target(smelly_repo.name, SERVICE, (TEN,)), other]
    run = FakeRun("incomplete", "complete", "complete", "complete")
    log = []
    failures = run_multiagent(
        targets, smelly_repo.parent, tmp_path / "output", run=run, log=log.append
    )
    assert failures == 1
    assert [c[0] for c in run.calls] == [SERVICE, *["orders/models.py"] * 3]
    assert "repo/orders.service/run-1: incomplete" in log


def test_error_before_the_run_starts_does_not_stop_the_batch(smelly_repo, tmp_path):
    def run(repo, target_file, smell_types, config, occurrence_ids):
        if target_file == "orders/missing.py":
            raise FileNotFoundError(target_file)
        return summary(1)

    targets = [
        Target(smelly_repo.name, "orders/missing.py", (TEN,)),
        Target(smelly_repo.name, SERVICE, (TEN,)),
    ]
    log = []
    failures = run_multiagent(
        targets, smelly_repo.parent, tmp_path / "output", 1, run=run, log=log.append
    )
    assert failures == 1
    assert "repo/orders/missing.py: FileNotFoundError: orders/missing.py" in log
    assert "repo/orders.service/run-1: complete" in log


def test_run_on_a_project_out_of_the_dataset_commit_fails(smelly_repo, tmp_path):
    target = Target(smelly_repo.name, SERVICE, (TEN,), "0" * 40)
    run = FakeRun("complete")
    log = []
    failures = run_multiagent(
        [target], smelly_repo.parent, tmp_path / "output", run=run, log=log.append
    )
    assert failures == 1 and run.calls == []
    assert "check it out" in log[0]


needs_dpy = pytest.mark.skipif(not dpy_path().exists(), reason="DPy not installed")


def test_cli_writes_the_progress_to_a_log(tmp_path):
    with pytest.raises(SystemExit) as finished:
        main(["analyze", "--output", str(tmp_path)])
    assert finished.value.code == 0
    lines = (tmp_path / "log" / "analyze.log").read_text("utf-8").splitlines()
    assert len(lines) == 9 and all("Written:" in line for line in lines)
    assert lines[0][19] == "Z"  # time in UTC: 2026-11-06T12:00:00Z


def test_cli_asks_for_the_project_in_the_dataset(smelly_repo, tmp_path, monkeypatch):
    dataset = tmp_path / "dataset" / "dataset.csv"
    monkeypatch.setattr(cli, "DATASET", dataset)
    args = [
        "--projects-dir",
        str(smelly_repo.parent),
        "--output",
        str(tmp_path / "output"),
    ]

    with pytest.raises(SystemExit, match="The dataset is missing"):
        main(["measure", *args])
    dataset.parent.mkdir()
    dataset.write_text(
        f"project,commit,file,occurrence_id,sampled\nhotel,a,b.py,{TEN},\n"
    )
    with pytest.raises(SystemExit, match="run the sample subcommand"):
        main(["measure", *args])
    dataset.write_text(
        f"project,commit,file,occurrence_id,sampled\nhotel,a,b.py,{TEN},1\n"
    )
    with pytest.raises(
        SystemExit, match="repo has no occurrences in the dataset sample"
    ):
        main(["measure", "--project", "repo", *args])


class OneFixAgent:
    def refactor(self, request):
        return AgentResponse(output=refactoring(BASE_CONSTANT, MAGIC_FIX))


@needs_dpy
def test_multiagent_runs_the_real_system_once_per_repetition(
    smelly_repo, tmp_path, monkeypatch
):
    monkeypatch.setenv("LLM_MODEL", "scripted")
    monkeypatch.setattr(refactor_supervisor, "make_agent", lambda *a: OneFixAgent())
    output = tmp_path / "output"
    target = Target(smelly_repo.name, SERVICE, (TEN,))

    log = []
    assert run_multiagent([target], smelly_repo.parent, output, 2, log=log.append) == 0
    assert run_multiagent([target], smelly_repo.parent, output, 2, log=log.append) == 0

    runs = completed_runs(target.runs_dir(output, "multiagent"), [TEN])
    assert [r["branch"] for r in runs] == [
        "refactor/orders.service/run-1",
        "refactor/orders.service/run-2",
    ]
    directory = target.runs_dir(output, "multiagent")
    outcome = (directory / "occurrence_outcomes_run-2.jsonl").read_text("utf-8")
    assert json.loads(outcome)["status"] == "resolved"
    assert len([line for line in log if "complete" in line]) == 2

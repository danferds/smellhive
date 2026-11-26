import pytest
from helpers import SERVICE

from smellhive.contracts import RunSummary
from smellhive.experiment import cli, execute
from smellhive.experiment.cli import main
from smellhive.experiment.execute import (
    RETRY_WAIT_S,
    progress_table,
    project_order,
    run_all,
)
from smellhive.experiment.selection import Target

TEN = "Magic number:shipping_cost:32:10"
UNLIMITED = {"usage": 1.5, "limit_remaining": None}


def write_runs(output, condition, target, *statuses):
    directory = target.runs_dir(output, condition)
    directory.mkdir(parents=True, exist_ok=True)
    start = len(list(directory.glob("summary_run-*.json")))
    for n, status in enumerate(statuses, start + 1):
        summary = RunSummary(
            run_id=f"{target.project}/{target.module}/run-{n}",
            target_file=target.file,
            branch=f"{condition}/{target.module}/run-{n}",
            status=status,
            smell_types=["Magic number"],
            occurrence_ids=list(target.occurrence_ids),
            model="m",
            temperature=0.0,
        )
        (directory / f"summary_run-{n}.json").write_text(summary.model_dump_json())


class FakeCommand:
    """Stands in for the subcommand: completes the project's runs in the condition,
    except in the rounds that must fail ("<project> <condition>": how many)."""

    def __init__(self, targets, output, failures=None):
        self.targets = targets
        self.output = output
        self.failures = dict(failures or {})
        self.calls = []

    def __call__(self, args):
        condition, project = args[0], args[2]
        self.calls.append(f"{project} {condition}")
        key = f"{project} {condition}"
        if self.failures.get(key):
            self.failures[key] -= 1
            for target in self.targets[project]:
                write_runs(self.output, condition, target, "incomplete")
            return 1
        for target in self.targets[project]:
            write_runs(self.output, condition, target, *["complete"] * 3)
        return 0


def two_projects():
    return {
        "a": [Target("a", SERVICE, (TEN,))],
        "b": [Target("b", SERVICE, (TEN,)), Target("b", "orders/models.py", (TEN,))],
    }


def test_projects_follow_the_order_of_the_candidates():
    candidates = [
        {"order": "2", "project": "a"},
        {"order": "", "project": "b"},
        {"order": "1", "project": "c"},
    ]
    assert project_order(["z", "b", "a", "c"], candidates) == ["c", "a", "b", "z"]


def test_table_counts_the_files_with_all_the_complete_runs(tmp_path):
    targets = two_projects()
    write_runs(tmp_path, "multiagent", targets["a"][0], *["complete"] * 3)
    write_runs(tmp_path, "multiagent", targets["b"][0], "complete", "incomplete")
    write_runs(tmp_path, "opencode", targets["b"][1], *["complete"] * 3)

    assert progress_table(targets, tmp_path, 3) == [
        "project  multiagent  opencode",
        "a        1/1         0/1",
        "b        0/2         1/2",
        "total    1/3         1/3",
    ]


def test_runs_each_project_with_both_conditions_and_skips_what_is_done(tmp_path):
    targets = two_projects()
    write_runs(tmp_path, "multiagent", targets["a"][0], *["complete"] * 3)
    command = FakeCommand(targets, tmp_path)
    waits, log = [], []

    finished = run_all(
        targets,
        "/projects",
        tmp_path,
        3,
        lambda: UNLIMITED,
        command,
        log.append,
        waits.append,
    )

    assert finished
    assert command.calls == ["a opencode", "b multiagent", "b opencode"]
    assert waits == []
    assert "b multiagent: start (0/2 files)" in log
    assert log[-5:] == [
        "Files with the 3 complete runs:",
        *progress_table(targets, tmp_path, 3),
    ]


def test_condition_that_stays_incomplete_is_retried_then_left_behind(tmp_path):
    targets = two_projects()
    command = FakeCommand(targets, tmp_path, {"a multiagent": 3, "b opencode": 1})
    waits, log = [], []

    finished = run_all(
        targets,
        "/projects",
        tmp_path,
        3,
        lambda: UNLIMITED,
        command,
        log.append,
        waits.append,
    )

    assert not finished
    assert command.calls == [
        *["a multiagent"] * 3,
        "a opencode",
        "b multiagent",
        *["b opencode"] * 2,
    ]
    assert waits == [RETRY_WAIT_S] * 3
    assert "a multiagent: still incomplete; moving on to the next" in log
    assert "b opencode: new attempt (1 of 2) in 10 min" in log


def test_stops_before_a_round_when_the_key_has_little_credit_left(tmp_path):
    targets = two_projects()
    command = FakeCommand(targets, tmp_path)
    credits = iter([{"usage": 30.0, "limit_remaining": 10.0}, ValueError("network")])
    low = {"usage": 38.5, "limit_remaining": 1.5}

    def credit():
        found = next(credits, low)
        if isinstance(found, Exception):
            raise found
        return found

    log = []
    finished = run_all(
        targets, "/projects", tmp_path, 3, credit, command, log.append, print
    )

    assert not finished
    assert command.calls == ["a multiagent", "a opencode"]
    assert "Credit: US$ 30.00 spent by the key, US$ 10.00 left." in log
    assert "Credit not checked (ValueError: network); going on." in log
    assert "Stopped before b multiagent." in log


@pytest.fixture
def experiment(tmp_path, monkeypatch):
    dataset = tmp_path / "dataset.csv"
    dataset.write_text(
        "project,commit,file,occurrence_id,sampled\n"
        f"repo,abc,{SERVICE},{TEN},1\nhotel,def,{SERVICE},{TEN},1\n",
        "utf-8",
    )
    candidates = tmp_path / "candidates.csv"
    candidates.write_text("order,project\n1,repo\n2,hotel\n", "utf-8")
    monkeypatch.setattr(cli, "DATASET", dataset)
    monkeypatch.setattr(cli, "CANDIDATES", candidates)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    monkeypatch.setenv("LLM_PROVIDER", "mistral")
    monkeypatch.setenv("LLM_API_KEY", "key")
    return tmp_path / "output"


def run(output, *args):
    with pytest.raises(SystemExit) as finished:
        main(["run", "--output", str(output), *args])
    return finished.value.code


def test_cli_shows_the_progress_without_running(experiment, capsys, monkeypatch):
    monkeypatch.setattr(execute, "subcommand", None)
    assert run(experiment, "--status") == 0
    assert capsys.readouterr().out.splitlines() == [
        "project  multiagent  opencode",
        "repo     0/1         0/1",
        "hotel    0/1         0/1",
        "total    0/2         0/2",
    ]
    assert not (experiment / "log").exists()


def test_cli_refuses_to_run_without_the_pinned_provider_or_a_valid_key(
    experiment, monkeypatch
):
    def rejected(key):
        raise ValueError("HTTP Error 401: Unauthorized")

    monkeypatch.setattr(execute, "key_status", rejected)
    monkeypatch.setattr(execute, "subcommand", None)
    assert run(experiment, "--projects-dir", "/projects").startswith(
        "OpenRouter did not accept the LLM_API_KEY in .env (ValueError: HTTP Error 401"
    )
    monkeypatch.setenv("LLM_PROVIDER", "")
    assert run(experiment, "--projects-dir", "/projects").startswith(
        "Set LLM_PROVIDER in .env"
    )
    assert run(experiment) == "Pass the projects folder in --projects-dir."
    assert run(experiment, "--project", "other") == (
        "Not in the dataset sample: other."
    )
    assert not (experiment / "log").exists()


def test_cli_takes_the_model_snapshot_once_and_runs_the_projects(
    experiment, monkeypatch
):
    targets = {
        name: [Target(name, SERVICE, (TEN,), commit)]
        for name, commit in (("repo", "abc"), ("hotel", "def"))
    }
    command = FakeCommand(targets, experiment)
    snapshots = []

    def subcommand(args):
        if args[0] != "model":
            return command(args)
        snapshots.append(args)
        experiment.mkdir(exist_ok=True)
        (experiment / "model.json").write_text("{}")
        return 0

    monkeypatch.setattr(execute, "subcommand", subcommand)
    monkeypatch.setattr(execute, "key_status", lambda key: UNLIMITED)

    assert run(experiment, "--projects-dir", "/projects", "--project", "hotel") == 0
    assert run(experiment, "--projects-dir", "/projects") == 0

    assert snapshots == [["model", "--output", str(experiment)]]
    assert command.calls == [
        "hotel multiagent",
        "hotel opencode",
        "repo multiagent",
        "repo opencode",
    ]
    log = (experiment / "log" / "run.log").read_text("utf-8")
    assert "Start: 2 projects (repo, hotel)" in log
    assert "the key has no limit, so the balance is not checked" in log

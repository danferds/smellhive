import pytest
from helpers import SERVICE

from py_smell_agents.contracts import RunSummary
from py_smell_agents.experiment import cli, execute
from py_smell_agents.experiment.cli import main
from py_smell_agents.experiment.execute import (
    RETRY_WAIT_S,
    progress_table,
    project_order,
    run_all,
)
from py_smell_agents.experiment.selection import Target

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
    """Substitui o subcomando: completa as execuções do projeto na condição,
    menos nas rodadas que devem falhar ("<projeto> <condição>": quantas)."""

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
        {"ordem": "2", "projeto": "a"},
        {"ordem": "", "projeto": "b"},
        {"ordem": "1", "projeto": "c"},
    ]
    assert project_order(["z", "b", "a", "c"], candidates) == ["c", "a", "b", "z"]


def test_table_counts_the_files_with_all_the_complete_runs(tmp_path):
    targets = two_projects()
    write_runs(tmp_path, "multiagente", targets["a"][0], *["complete"] * 3)
    write_runs(tmp_path, "multiagente", targets["b"][0], "complete", "incomplete")
    write_runs(tmp_path, "opencode", targets["b"][1], *["complete"] * 3)

    assert progress_table(targets, tmp_path, 3) == [
        "projeto  multiagente  opencode",
        "a        1/1          0/1",
        "b        0/2          1/2",
        "total    1/3          1/3",
    ]


def test_runs_each_project_with_both_conditions_and_skips_what_is_done(tmp_path):
    targets = two_projects()
    write_runs(tmp_path, "multiagente", targets["a"][0], *["complete"] * 3)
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
    assert command.calls == ["a opencode", "b multiagente", "b opencode"]
    assert waits == []
    assert "b multiagente: início (0/2 arquivos)" in log
    assert log[-5:] == [
        "Arquivos com as 3 execuções completas:",
        *progress_table(targets, tmp_path, 3),
    ]


def test_condition_that_stays_incomplete_is_retried_then_left_behind(tmp_path):
    targets = two_projects()
    command = FakeCommand(targets, tmp_path, {"a multiagente": 3, "b opencode": 1})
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
        *["a multiagente"] * 3,
        "a opencode",
        "b multiagente",
        *["b opencode"] * 2,
    ]
    assert waits == [RETRY_WAIT_S] * 3
    assert "a multiagente: ficou incompleto; segue para o próximo" in log
    assert "b opencode: nova tentativa (1 de 2) em 10 min" in log


def test_stops_before_a_round_when_the_key_has_little_credit_left(tmp_path):
    targets = two_projects()
    command = FakeCommand(targets, tmp_path)
    credits = iter([{"usage": 30.0, "limit_remaining": 10.0}, ValueError("rede")])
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
    assert command.calls == ["a multiagente", "a opencode"]
    assert "Crédito: US$ 30.00 gastos pela chave, US$ 10.00 restantes." in log
    assert "Crédito não consultado (ValueError: rede); segue." in log
    assert "Parado antes de b multiagente." in log


@pytest.fixture
def experiment(tmp_path, monkeypatch):
    dataset = tmp_path / "dataset.csv"
    dataset.write_text(
        "projeto,commit,arquivo,occurrence_id,amostra\n"
        f"repo,abc,{SERVICE},{TEN},1\nhotel,def,{SERVICE},{TEN},1\n",
        "utf-8",
    )
    candidates = tmp_path / "candidatos.csv"
    candidates.write_text("ordem,projeto\n1,repo\n2,hotel\n", "utf-8")
    monkeypatch.setattr(cli, "DATASET", dataset)
    monkeypatch.setattr(cli, "CANDIDATES", candidates)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    monkeypatch.setenv("LLM_PROVIDER", "mistral")
    monkeypatch.setenv("LLM_API_KEY", "chave")
    return tmp_path / "saida"


def executar(output, *args):
    with pytest.raises(SystemExit) as finished:
        main(["executar", "--saida", str(output), *args])
    return finished.value.code


def test_cli_shows_the_progress_without_running(experiment, capsys, monkeypatch):
    monkeypatch.setattr(execute, "subcommand", None)
    assert executar(experiment, "--situacao") == 0
    assert capsys.readouterr().out.splitlines() == [
        "projeto  multiagente  opencode",
        "repo     0/1          0/1",
        "hotel    0/1          0/1",
        "total    0/2          0/2",
    ]
    assert not (experiment / "log").exists()


def test_cli_refuses_to_run_without_the_pinned_provider_or_a_valid_key(
    experiment, monkeypatch
):
    def rejected(key):
        raise ValueError("HTTP Error 401: Unauthorized")

    monkeypatch.setattr(execute, "key_status", rejected)
    monkeypatch.setattr(execute, "subcommand", None)
    assert executar(experiment, "--projetos", "/projects").startswith(
        "O OpenRouter não aceitou a LLM_API_KEY do .env (ValueError: HTTP Error 401"
    )
    monkeypatch.setenv("LLM_PROVIDER", "")
    assert executar(experiment, "--projetos", "/projects").startswith(
        "Defina LLM_PROVIDER no .env"
    )
    assert executar(experiment) == "Informe a pasta dos projetos em --projetos."
    assert executar(experiment, "--projeto", "outro") == (
        "Fora da amostra do dataset: outro."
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
        if args[0] != "modelo":
            return command(args)
        snapshots.append(args)
        experiment.mkdir(exist_ok=True)
        (experiment / "modelo.json").write_text("{}")
        return 0

    monkeypatch.setattr(execute, "subcommand", subcommand)
    monkeypatch.setattr(execute, "key_status", lambda key: UNLIMITED)

    assert executar(experiment, "--projetos", "/projects", "--projeto", "hotel") == 0
    assert executar(experiment, "--projetos", "/projects") == 0

    assert snapshots == [["modelo", "--saida", str(experiment)]]
    assert command.calls == [
        "hotel multiagente",
        "hotel opencode",
        "repo multiagente",
        "repo opencode",
    ]
    log = (experiment / "log" / "executar.log").read_text("utf-8")
    assert "Início: 2 projetos (repo, hotel)" in log
    assert "a chave não tem limite, então o saldo não é conferido" in log

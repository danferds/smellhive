import json
import subprocess

import pytest
from conftest import git_commit
from helpers import BASE_CONSTANT, MAGIC_FIX, SERVICE, refactoring

from py_smell_agents import refactor_supervisor
from py_smell_agents.agents.base import AgentResponse
from py_smell_agents.analysis.smell_detector import dpy_path
from py_smell_agents.contracts import RunSummary, TokenUsage
from py_smell_agents.graph import RunConfig, run_file

pytestmark = pytest.mark.skipif(not dpy_path().exists(), reason="DPy não instalado")

TEN = "Magic number:shipping_cost:32:10"
RATE = "Magic number:shipping_cost:32:2.5"
BRANCH = "refactor/orders.service/run-1"

TEN_FIX = refactoring(BASE_CONSTANT, MAGIC_FIX)
RATE_FIX = refactoring(  # depois do TEN_FIX, a linha 32 passou a ser a 33
    (SERVICE, "CENTS = 2\n", "CENTS = 2\nSHIPPING_RATE = 2.5\n"),
    (SERVICE, "weight * 2.5 + BASE_SHIPPING", "weight * SHIPPING_RATE + BASE_SHIPPING"),
)
BOTH_FIX = refactoring(  # resolve o 10 e, junto, o 2.5
    (SERVICE, "CENTS = 2\n", "CENTS = 2\nSHIPPING_RATE = 2.5\nBASE_SHIPPING = 10\n"),
    (SERVICE, "weight * 2.5 + 10", "weight * SHIPPING_RATE + BASE_SHIPPING"),
)


class AgentById:
    """Agente simulado: uma resposta (ou exceção) por occurrence_id."""

    def __init__(self, answers):
        self.answers = answers
        self.requests = []

    def refactor(self, request):
        self.requests.append(request)
        answer = self.answers[request.occurrence.occurrence_id]
        if isinstance(answer, Exception):
            raise answer
        return AgentResponse(output=answer, tokens=TokenUsage(input=100, output=20))


@pytest.fixture
def run(smelly_repo, tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "scripted")
    monkeypatch.setenv("LLM_PROVIDER", "mistral")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "high")
    monkeypatch.setenv("LLM_MAX_TOKENS", "393216")

    def run(answers, smell_types=("Magic number",), **options):
        agent = AgentById(answers)
        monkeypatch.setattr(refactor_supervisor, "make_agent", lambda *args: agent)
        config = RunConfig(runs_dir=str(tmp_path / "runs"))
        summary = run_file(smelly_repo, SERVICE, list(smell_types), config, **options)
        return summary, agent

    return run


def results(tmp_path):
    return tmp_path / "runs" / "repo" / "orders.service"


def outcomes(tmp_path):
    path = results(tmp_path) / "occurrence_outcomes_run-1.jsonl"
    return [json.loads(line) for line in path.read_text("utf-8").splitlines()]


def git(repo, *args):
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.split("\n")[:-1]


def test_resolves_the_occurrences_following_shifted_lines(run, smelly_repo, tmp_path):
    summary, agent = run({TEN: TEN_FIX, RATE: RATE_FIX})

    assert summary.status == "complete" and summary.error is None
    assert summary.outcomes == {"resolved": 2}
    assert summary.tokens == TokenUsage(input=200, output=40)
    assert summary.smell_types == ["Magic number"]
    assert (summary.model, summary.provider, summary.reasoning_effort) == (
        "scripted",
        "mistral",
        "high",
    )
    assert summary.max_tokens == 393216
    # o 2.5 foi achado na linha nova, mas o id e a linha do registro são os iniciais
    second = agent.requests[1].occurrence
    assert (second.occurrence_id, second.line_start) == (RATE, 33)
    assert [(o["occurrence_id"], o["line"]) for o in outcomes(tmp_path)] == [
        (TEN, 32),
        (RATE, 32),
    ]
    assert git(smelly_repo, "log", "--format=%s", BRANCH) == [RATE, TEN, "inicial"]
    assert len(git(smelly_repo, "worktree", "list")) == 1  # worktree removido
    saved = (results(tmp_path) / "summary_run-1.json").read_text("utf-8")
    assert RunSummary.model_validate_json(saved) == summary
    assert (results(tmp_path) / "smells_detected_run-1.json").exists()


def test_occurrence_removed_with_another_is_skipped(run, tmp_path):
    summary, agent = run({TEN: BOTH_FIX})

    assert summary.status == "complete"
    assert summary.outcomes == {"resolved": 1, "skipped": 1}
    assert len(agent.requests) == 1
    skipped = outcomes(tmp_path)[1]
    assert skipped["occurrence_id"] == RATE
    assert skipped["reason"] == "removed_by_other_occurrence"
    assert skipped["removed_by"] == TEN


def test_failure_stops_the_run_and_keeps_partial_results(run, smelly_repo, tmp_path):
    summary, _ = run({TEN: TEN_FIX, RATE: RuntimeError("provedor fora do ar")})

    assert summary.status == "incomplete"
    assert summary.error == "RuntimeError: provedor fora do ar"
    assert summary.outcomes == {"resolved": 1}
    assert git(smelly_repo, "log", "--format=%s", BRANCH) == [TEN, "inicial"]
    assert len(git(smelly_repo, "worktree", "list")) == 1


def test_only_the_chosen_occurrences_are_processed(run, smelly_repo, tmp_path):
    summary, agent = run({TEN: TEN_FIX}, occurrence_ids=[TEN])

    assert summary.status == "complete"
    assert summary.outcomes == {"resolved": 1}
    assert summary.occurrence_ids == [TEN]
    assert summary.base_commit == git(smelly_repo, "rev-parse", "HEAD")[0]
    assert [r.occurrence.occurrence_id for r in agent.requests] == [TEN]
    assert [o["occurrence_id"] for o in outcomes(tmp_path)] == [TEN]


def test_unknown_occurrence_stops_the_run(run):
    summary, agent = run({}, occurrence_ids=["Magic number:shipping_cost:99:7"])

    assert summary.status == "incomplete"
    assert summary.error == (
        "ValueError: Ocorrências não encontradas: Magic number:shipping_cost:99:7"
    )
    assert agent.requests == []


def test_each_node_is_reported_when_it_starts_and_ends(run):
    updates = []
    summary, _ = run(
        {TEN: TEN_FIX}, occurrence_ids=[TEN], on_update=lambda *u: updates.append(u)
    )

    started = [node for node, update in updates if update is None]
    finished = [node for node, update in updates if update is not None]
    assert started[:3] == ["Preparando", "VerificandoTestes", "SmellDetector"]
    assert finished[:4] == [
        "Preparando",
        "VerificandoTestes",
        "SmellDetector",
        "StructuralAnalyzer",
    ]
    lifecycle = ["Baseline", "Raciocinando", "Aplicando", "Validando", "Resolvida"]
    assert [node for node in started if node in lifecycle] == lifecycle  # subgrafo
    assert finished[-1] == "Finalizando"
    assert updates[-1][1]["summary"] == summary
    attempts = [u["last_attempt"] for _, u in updates if u and "last_attempt" in u]
    assert [(a.occurrence_id, a.attempt, a.reason) for a in attempts] == [
        (TEN, 1, None)
    ]


def test_tests_that_do_not_run_stop_the_run_before_the_agents(run, smelly_repo):
    for name in ("test_service.py", "test_checkout.py"):
        test = smelly_repo / "tests" / name
        code = test.read_text("utf-8")
        test.write_text("import modulo_inexistente\n" + code, "utf-8")
    git_commit(smelly_repo, "testes sem a dependência")

    summary, agent = run({TEN: TEN_FIX})

    assert summary.status == "incomplete"
    assert summary.error.startswith("Os testes relacionados não rodam antes da")
    assert "No module named 'modulo_inexistente'" in summary.error
    assert agent.requests == []
    assert summary.outcomes == {}
    assert len(git(smelly_repo, "worktree", "list")) == 1


def test_module_with_import_error_is_recorded(run, smelly_repo):
    (smelly_repo / "tests" / "test_extra.py").write_text(
        "import modulo_inexistente\nfrom orders.service import shipping_cost\n"
    )
    git_commit(smelly_repo, "teste sem a dependência")

    summary, _ = run({TEN: TEN_FIX}, occurrence_ids=[TEN])

    assert summary.status == "complete"
    assert summary.uncollected_tests == ["tests.test_extra"]


def test_unknown_smell_type_is_rejected_before_creating_a_branch(run, smelly_repo):
    with pytest.raises(ValueError, match="Sem agente para: Long Method"):
        run({}, smell_types=["Long Method"])
    assert git(smelly_repo, "branch", "--list", "refactor/*") == []

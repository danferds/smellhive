import json
import subprocess
from types import SimpleNamespace

import pytest
from helpers import (
    BASE_CONSTANT,
    MAGIC_FIX,
    NO_OUTPUT_ERROR,
    SERVICE,
    ScriptedAgent,
    refactoring,
)

from py_smell_agents.analysis.smell_detector import detect_occurrences, dpy_path
from py_smell_agents.analysis.structural_analyzer import analyze_structure
from py_smell_agents.contracts import TestSummary, TokenUsage
from py_smell_agents.occurrence_lifecycle import LifecycleContext, run_occurrence
from py_smell_agents.run_output import RunOutput
from py_smell_agents.transformation import targeted_test_runner

pytestmark = pytest.mark.skipif(not dpy_path().exists(), reason="DPy não instalado")

MAGIC_10_ID = "Magic number:shipping_cost:32:10"
TEST_SERVICE = "tests/test_service.py"

# Respostas do agente simulado, uma para cada motivo de falha
NOT_FOUND = refactoring((SERVICE, "return weight * 2.6 + 10", "return 0"))
WEAKENS_TESTS = refactoring(
    (TEST_SERVICE, '    assert status_label("lost") is None\n', "")
)
SYNTAX_ERROR = refactoring((SERVICE, "weight * 2.5 + 10", "weight * (2.5 + 10"))
BREAKS_TESTS = refactoring(
    (SERVICE, "CENTS = 2\n", "CENTS = 2\nBASE_SHIPPING = 12\n"), MAGIC_FIX
)
KEEPS_SMELL = refactoring((SERVICE, "weight * 2.5 + 10", "weight * 2.50 + 10"))
NO_OUTPUT = None
CORRECT = refactoring(
    BASE_CONSTANT, MAGIC_FIX, justification="Constante nomeada para o frete base."
)


@pytest.fixture
def lifecycle(workspace, tmp_path, monkeypatch):
    smells = detect_occurrences(workspace.path, SERVICE)
    occurrence = next(o for o in smells if o.occurrence_id == MAGIC_10_ID)
    output = RunOutput.for_workspace(workspace, tmp_path / "runs")
    structure = analyze_structure(workspace.path, SERVICE)

    # conta as execuções de baseline (TestBaseline.ensure)
    baseline_runs = []
    original_run_tests = targeted_test_runner.run_tests

    def counting_run_tests(*args, **kwargs):
        baseline_runs.append(args)
        return original_run_tests(*args, **kwargs)

    monkeypatch.setattr(targeted_test_runner, "run_tests", counting_run_tests)

    def run(*outputs):
        agent = ScriptedAgent(*outputs)
        context = LifecycleContext(
            workspace=workspace,
            agent=agent,
            output=output,
            structure=structure,
            model="scripted",
            temperature=0.0,
        )
        return run_occurrence(occurrence, smells, context), agent

    return SimpleNamespace(
        run=run, output=output, workspace=workspace, baseline_runs=baseline_runs
    )


def test_resolved_on_third_attempt(lifecycle):
    state, agent = lifecycle.run(NOT_FOUND, SYNTAX_ERROR, CORRECT)
    outcome = state["outcome"]

    assert outcome.status == "resolved"
    assert outcome.attempts == 3
    assert outcome.attempt_reasons == ["snippet_not_found", "syntax_error", None]
    assert outcome.reason is None and outcome.last_error is None
    assert (outcome.syntax_ok, outcome.smell_removed, outcome.tests_ok) == (True,) * 3
    assert outcome.files_changed == [SERVICE]
    assert outcome.tests == TestSummary(selected=18, passed=18, failed=0, broken=0)
    assert outcome.tokens == TokenUsage(input=300, output=60)
    assert outcome.run_id == "repo/orders.service/run-1"
    assert len(lifecycle.baseline_runs) == 1  # baseline uma vez por ocorrência

    # o agente recebe a tentativa anterior e o erro a partir da 2ª tentativa
    first, second, third = agent.requests
    assert first.previous is None
    assert second.previous.reason == "snippet_not_found"
    assert "old_code was not found" in second.previous.error
    assert third.previous.output == SYNTAX_ERROR
    assert "never closed" in third.previous.error
    # e, a partir da 3ª, o histórico das tentativas antes da anterior
    assert first.earlier == [] and second.earlier == []
    assert [a.reason for a in third.earlier] == ["snippet_not_found"]

    # resultados gravados e commit no branch da execução
    lines = lifecycle.output.outcomes_path.read_text("utf-8").splitlines()
    assert lines == [outcome.to_json_line()]
    attempts = [json.loads(line) for line in attempts_lines(lifecycle)]
    assert [a.get("reason") for a in attempts] == [
        "snippet_not_found",
        "syntax_error",
        None,
    ]
    assert [a["attempt"] for a in attempts] == [1, 2, 3]
    assert attempts[2]["output"]["plan"] == "plano"
    assert attempts[2]["tokens"] == {"input": 100, "output": 20}
    assert attempts[2]["tool_calls"] == [
        "read_function(file='orders/service.py', name='x')"
    ]
    patch = lifecycle.output.diffs_dir / "Magic number_shipping_cost_32_10.patch"
    assert "+BASE_SHIPPING = 10" in patch.read_text("utf-8")
    message = subprocess.run(
        ["git", "log", "-1", "--format=%B"],
        cwd=lifecycle.workspace.path,
        capture_output=True,
        text=True,
    ).stdout
    assert message.startswith(MAGIC_10_ID)
    assert "Constante nomeada para o frete base." in message
    assert MAGIC_10_ID not in [o.occurrence_id for o in state["smells_after"]]


def test_unresolved_after_five_failures(lifecycle):
    workspace = lifecycle.workspace
    head = workspace.head()
    originals = {f: (workspace.path / f).read_bytes() for f in (SERVICE, TEST_SERVICE)}

    state, agent = lifecycle.run(
        NOT_FOUND, WEAKENS_TESTS, NO_OUTPUT, BREAKS_TESTS, KEEPS_SMELL
    )
    outcome = state["outcome"]

    assert outcome.status == "unresolved"
    assert outcome.attempts == 5
    assert outcome.attempt_reasons == [
        "snippet_not_found",
        "tests_weakened",
        "no_output",
        "tests_failed",
        "smell_not_removed",
    ]
    # tentativa sem resposta: nada é aplicado e a próxima recebe o erro
    assert agent.requests[3].previous.reason == "no_output"
    assert agent.requests[3].previous.output is None
    assert agent.requests[3].previous.error == NO_OUTPUT_ERROR
    no_output = json.loads(attempts_lines(lifecycle)[2])
    assert no_output["reason"] == "no_output" and "output" not in no_output
    assert outcome.reason == "smell_not_removed"
    assert outcome.last_error.startswith("DPy still reports the smell: Magic number 10")
    assert (outcome.syntax_ok, outcome.smell_removed, outcome.tests_ok) == (
        True,
        False,
        True,
    )
    assert outcome.files_changed == []
    assert outcome.smells_introduced == {}
    assert "test_shipping_cost" in agent.requests[4].previous.error

    # nada fica no worktree nem no branch
    assert workspace.head() == head
    assert workspace.changed_files() == []
    for file, data in originals.items():
        assert (workspace.path / file).read_bytes() == data
    assert not lifecycle.output.diffs_dir.exists()
    assert len(lifecycle.output.outcomes_path.read_text("utf-8").splitlines()) == 1
    assert len(attempts_lines(lifecycle)) == 5


def attempts_lines(lifecycle):
    return lifecycle.output.attempts_path.read_text("utf-8").splitlines()

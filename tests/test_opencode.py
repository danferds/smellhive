import json
import subprocess
import sys
from pathlib import Path

import pytest
from helpers import FAKE_OPENCODE, SERVICE, occurrence

from py_smell_agents.analysis.smell_detector import MODULE_SCOPE, dpy_path
from py_smell_agents.contracts import TokenUsage
from py_smell_agents.experiment.opencode import (
    opencode_config,
    pinned_provider,
    reasoning_effort,
    render_prompt,
    run_opencode,
    session_tokens,
)
from py_smell_agents.experiment.selection import Target

TEN = "Magic number:shipping_cost:32:10"
RATE = "Magic number:shipping_cost:32:2.5"
MODEL = "openrouter/qwen/qwen3-coder-next"

pytestmark = pytest.mark.skipif(not dpy_path().exists(), reason="DPy não instalado")


@pytest.fixture
def opencode(smelly_repo, tmp_path, monkeypatch):
    fake = tmp_path / "fake_opencode.py"
    fake.write_text(FAKE_OPENCODE, "utf-8")
    log = tmp_path / "fake.json"
    monkeypatch.setenv("FAKE_OPENCODE_LOG", str(log))
    monkeypatch.setenv("LLM_API_KEY", "chave-teste")
    monkeypatch.setenv("LLM_PROVIDER", "mistral")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "high")
    monkeypatch.setenv("LLM_MAX_TOKENS", "393216")
    output = tmp_path / "saida"

    def run(mode, ids=(TEN,), timeout=600, repetitions=1):
        monkeypatch.setenv("FAKE_OPENCODE_MODE", mode)
        target = Target(smelly_repo.name, SERVICE, ids)
        lines = []
        failures = run_opencode(
            [target],
            smelly_repo.parent,
            output,
            MODEL,
            repetitions=repetitions,
            timeout=timeout,
            command=[sys.executable, str(fake)],
            log=lines.append,
        )
        directory = target.runs_dir(output, "opencode")
        summary = json.loads((directory / "summary_run-1.json").read_text("utf-8"))
        path = directory / "occurrence_outcomes_run-1.jsonl"
        outcomes = (
            [json.loads(line) for line in path.read_text("utf-8").splitlines()]
            if path.exists()
            else []
        )
        called = json.loads(log.read_text("utf-8")) if log.exists() else None
        return failures, summary, outcomes, directory, called

    return run


def git(repo, *args):
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=True
    ).stdout


def test_prompt_lists_the_occurrences_with_what_the_system_receives():
    ten = occurrence("Magic number", "shipping_cost", 32, "Magic number 10 used.")
    method = occurrence("Long method", "report", 5, "Method 'report' is too long.")
    method = method.model_copy(update={"line_end": 60, "class_name": "Report"})
    module = occurrence("Magic number", MODULE_SCOPE, 3, "Magic number 7 used.")
    prompt = render_prompt(SERVICE, [ten, method, module])
    assert prompt.startswith(f"Refactor the file {SERVICE} to remove the code smells")
    assert "1. Magic number\n   - DPy: Magic number 10 used.\n" in prompt
    assert "   - scope: shipping_cost\n   - line: 32" in prompt
    assert "   - scope: Report.report\n   - lines: 5-60" in prompt
    assert "   - scope: module level" in prompt
    assert prompt.endswith("Edit the files in this repository directly.\n")


def test_config_keeps_a_single_agent_without_the_web_at_the_system_temperature():
    config = opencode_config(MODEL, 0.0)
    assert config["model"] == config["small_model"] == MODEL
    assert config["permission"]["task"] == "deny"
    assert config["permission"]["webfetch"] == "deny"
    assert config["permission"]["websearch"] == "deny"
    assert config["agent"]["build"]["temperature"] == 0.0
    assert "provider" not in config


def test_openrouter_provider_is_pinned_in_the_model_options(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mistral")
    assert pinned_provider(MODEL) == "mistral"
    assert pinned_provider("anthropic/claude-sonnet") is None
    config = opencode_config(MODEL, 0.0, "mistral")
    models = config["provider"]["openrouter"]["models"]
    assert models == {
        "qwen/qwen3-coder-next": {
            "options": {"provider": {"only": ["mistral"], "allow_fallbacks": False}}
        }
    }


def test_reasoning_effort_of_the_system_goes_to_the_model_options(monkeypatch):
    monkeypatch.setenv("LLM_REASONING_EFFORT", "high")
    assert reasoning_effort(MODEL) == "high"
    assert reasoning_effort("anthropic/claude-sonnet") is None
    options = opencode_config(MODEL, 0.0, "mistral", "high")["provider"]["openrouter"]
    assert options["models"]["qwen/qwen3-coder-next"]["options"] == {
        "provider": {"only": ["mistral"], "allow_fallbacks": False},
        "reasoning": {"effort": "high"},
    }
    alone = opencode_config(MODEL, 0.0, reasoning_effort="high")["provider"]
    assert alone["openrouter"]["models"]["qwen/qwen3-coder-next"]["options"] == {
        "reasoning": {"effort": "high"}
    }


def test_result_is_committed_and_judged_like_the_system(opencode, smelly_repo):
    failures, summary, outcomes, directory, called = opencode("fix", (TEN, RATE))

    assert failures == 0
    assert summary["status"] == "complete" and summary["final_valid"] is True
    assert summary["branch"] == "opencode/orders.service/run-1"
    assert summary["files_changed"] == [SERVICE]
    assert summary["opencode_version"] == "1.19.5-fake"
    assert [(o["occurrence_id"], o["status"], o.get("reason")) for o in outcomes] == [
        (TEN, "resolved", None),
        (RATE, "unresolved", "smell_not_removed"),
    ]
    log = git(smelly_repo, "log", "--format=%s", summary["branch"]).splitlines()
    assert log[0] == "OpenCode repo/orders.service/run-1"

    prompt = (directory / "prompt_run-1.md").read_text("utf-8")
    assert called["args"] == ["run", "--model", MODEL, "--auto", prompt]
    assert called["config"]["permission"]["task"] == "deny"
    models = called["config"]["provider"]["openrouter"]["models"]
    assert models["qwen/qwen3-coder-next"]["options"]["reasoning"] == {"effort": "high"}
    assert (called["openrouter"], called["llm"]) == ("chave-teste", None)
    assert (summary["provider"], summary["reasoning_effort"]) == ("mistral", "high")
    assert (called["output_token_max"], summary["max_tokens"]) == ("393216", 393216)
    session = json.loads((directory / "session_run-1.json").read_text("utf-8"))
    assert session["info"]["id"] == "ses_fake"
    assert summary["tokens"] == {"input": 150, "output": 25}
    assert summary["duration_s"] > 0


def test_opencode_session_is_created_in_the_working_copy(opencode, monkeypatch):
    # um shell no meio deixa o PWD do processo pai, e o OpenCode cria a sessão nele
    monkeypatch.setenv("PWD", "/app")
    called = opencode("fix")[4]
    assert Path(called["pwd"]).resolve() == Path(called["cwd"]).resolve()
    assert "py-smell-" in called["pwd"]


def test_session_without_token_counts_has_no_tokens():
    assert session_tokens({"messages": [{"info": {"role": "user"}}]}) is None
    two = {"input": 10, "output": 2}
    session = {"messages": [{"info": {"tokens": two}}, {"info": {"tokens": two}}]}
    assert session_tokens(session) == TokenUsage(input=20, output=4)


@pytest.mark.parametrize(
    ("mode", "reason", "tests_ok"),
    [
        ("break", "syntax_error", None),
        ("tests", "tests_failed", False),
        ("weaken", "tests_weakened", False),
    ],
)
def test_invalid_final_state_fails_every_occurrence(opencode, mode, reason, tests_ok):
    _, summary, outcomes, _, _ = opencode(mode)
    assert summary["status"] == "complete" and summary["final_valid"] is False
    assert summary.get("tests_ok") == tests_ok
    assert [(o["status"], o["reason"]) for o in outcomes] == [("unresolved", reason)]


def test_timeout_keeps_what_was_done_and_is_recorded(opencode, smelly_repo):
    _, summary, outcomes, _, _ = opencode("sleep", timeout=3)
    assert summary["status"] == "complete" and summary["timed_out"] is True
    assert [o["reason"] for o in outcomes] == ["smell_not_removed"]
    tip = git(smelly_repo, "rev-parse", summary["branch"]).strip()
    assert tip == summary["base_commit"]


def test_opencode_error_leaves_the_run_incomplete(opencode):
    failures, summary, outcomes, _, _ = opencode("fail", repetitions=3)
    assert failures == 1
    assert summary["status"] == "incomplete"
    assert "código 1" in summary["error"] and "invalid API key" in summary["error"]
    assert outcomes == []

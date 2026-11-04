import threading
import time

import pytest
from fastapi.testclient import TestClient
from helpers import BASE_CONSTANT, MAGIC_FIX, SERVICE, refactoring

from py_smell_agents import refactor_supervisor
from py_smell_agents.agents.base import AgentResponse
from py_smell_agents.analysis.smell_detector import dpy_path
from py_smell_agents.api import jobs
from py_smell_agents.api.app import create_app
from py_smell_agents.api.models import RefactorRequest
from py_smell_agents.contracts import RunSummary, TokenUsage
from py_smell_agents.graph import RunConfig, run_file

needs_dpy = pytest.mark.skipif(not dpy_path().exists(), reason="DPy não instalado")

TEN = "Magic number:shipping_cost:32:10"
SUMMARY = RunSummary(
    run_id="repo/orders.service/run-1",
    target_file=SERVICE,
    branch="refactor/orders.service/run-1",
    smell_types=["Magic number"],
    model="fake",
    temperature=0.0,
)


class FakeRunner:
    """Execução simulada: informa os updates e, com hold=True, espera ser
    liberada antes de terminar."""

    def __init__(self, error=None, hold=False, updates=()):
        self.error = error
        self.updates = updates
        self.requests = []
        self.release = threading.Event()
        if not hold:
            self.release.set()

    def __call__(self, request, on_update):
        self.requests.append(request)
        for node, update in self.updates:
            on_update(node, update)
        self.release.wait(5)
        if self.error:
            raise self.error
        return SUMMARY


def post(client, repo, **fields):
    body = {"repo_path": str(repo), "target_file": SERVICE, **fields}
    return client.post("/refactor", json=body)


def wait(client, job_id, until=("finished", "failed")):
    for _ in range(3000):
        job = client.get(f"/refactor/{job_id}").json()
        if job["status"] in until:
            return job
        time.sleep(0.01)
    raise AssertionError(f"o pedido ficou em {job['status']}")


def test_request_runs_and_returns_the_summary(smelly_repo):
    runner = FakeRunner()
    with TestClient(create_app(runner)) as client:
        response = post(client, smelly_repo, smell_types=["Magic number"])
        assert response.status_code == 202
        assert response.json()["status"] == "queued"
        job = wait(client, response.json()["job_id"])
    assert job["status"] == "finished"
    assert job["summary"] == SUMMARY.model_dump()
    assert runner.requests[0].smell_types == ["Magic number"]


def test_requests_run_one_at_a_time_in_order(smelly_repo):
    runner = FakeRunner(hold=True)
    with TestClient(create_app(runner)) as client:
        first = post(client, smelly_repo).json()["job_id"]
        second = post(client, smelly_repo, temperature=0.5).json()["job_id"]
        wait(client, first, until=("running",))
        assert client.get(f"/refactor/{second}").json()["status"] == "queued"
        runner.release.set()
        assert wait(client, second)["status"] == "finished"
    assert [r.temperature for r in runner.requests] == [0.0, 0.5]


def test_progress_is_shown_while_running(smelly_repo):
    updates = [
        ("Preparando", {"summary": SUMMARY}),
        ("SmellDetector", {"pending": [1, 2]}),
    ]
    runner = FakeRunner(hold=True, updates=updates)
    with TestClient(create_app(runner)) as client:
        job_id = post(client, smelly_repo).json()["job_id"]
        progress = wait(client, job_id, until=("running",))["progress"]
        early = client.get(f"/refactor/{job_id}/results")
        runner.release.set()
        wait(client, job_id)
    assert progress["run_id"] == "repo/orders.service/run-1"
    assert progress["total"] == 2
    assert early.status_code == 409  # resultados só no fim


def test_failed_run_reports_the_error(smelly_repo):
    runner = FakeRunner(error=RuntimeError("git worktree add falhou"))
    with TestClient(create_app(runner)) as client:
        job = wait(client, post(client, smelly_repo).json()["job_id"])
    assert job["status"] == "failed"
    assert job["error"] == "RuntimeError: git worktree add falhou"
    assert job["summary"] is None


def test_invalid_requests_are_rejected_before_the_queue(smelly_repo, tmp_path):
    runner = FakeRunner()
    with TestClient(create_app(runner)) as client:
        assert post(client, tmp_path).status_code == 400  # não é repositório git
        missing = post(client, smelly_repo, target_file="orders/missing.py")
        assert missing.status_code == 400
        outside = post(client, smelly_repo, target_file="../outside.py")
        assert outside.status_code == 400
        unknown = post(client, smelly_repo, smell_types=["Long Method"])
        assert unknown.status_code == 422  # o nome do DPy é "Long method"
        assert client.get("/refactor/nada").status_code == 404
        assert client.get("/refactor/nada/results").status_code == 404
        assert (
            client.get("/files", params={"repo_path": str(tmp_path)}).status_code == 400
        )
    assert runner.requests == []


def test_lists_the_python_files_of_the_repository(smelly_repo):
    with TestClient(create_app(FakeRunner())) as client:
        files = client.get("/files", params={"repo_path": str(smelly_repo)}).json()
    assert {SERVICE, "orders/checkout.py", "tests/test_service.py"} <= set(
        files["files"]
    )


@needs_dpy
def test_analysis_shows_the_code_the_smells_and_the_tests(smelly_repo):
    body = {"repo_path": str(smelly_repo), "target_file": SERVICE}
    with TestClient(create_app(FakeRunner())) as client:
        analysis = client.post("/analysis", json=body).json()
    assert analysis["source"].startswith("# Projeto de exemplo")
    assert TEN in {o["occurrence_id"] for o in analysis["occurrences"]}
    assert analysis["tests"]["files"] == [
        "tests/test_checkout.py",
        "tests/test_service.py",
    ]
    assert set(analysis["tests"]["outcomes"].values()) == {"passed"}


@needs_dpy
def test_progress_and_results_of_a_run(smelly_repo, tmp_path, monkeypatch):
    class Agent:
        def refactor(self, request):
            fix = refactoring(BASE_CONSTANT, MAGIC_FIX)
            return AgentResponse(output=fix, tokens=TokenUsage(input=100, output=20))

    monkeypatch.setenv("LLM_MODEL", "scripted")
    monkeypatch.setattr(refactor_supervisor, "make_agent", lambda *args: Agent())
    config = RunConfig(runs_dir=str(tmp_path / "runs"))

    def runner(request, on_update):
        return run_file(
            request.repo_path,
            request.target_file,
            config=config,
            occurrence_ids=request.occurrence_ids,
            on_update=on_update,
        )

    with TestClient(create_app(runner)) as client:
        job_id = post(client, smelly_repo, occurrence_ids=[TEN]).json()["job_id"]
        job = wait(client, job_id)
        results = client.get(f"/refactor/{job_id}/results").json()

    progress = job["progress"]
    assert job["summary"]["status"] == "complete"
    assert progress["branch"] == "refactor/orders.service/run-1"
    assert (progress["total"], progress["current"]) == (1, None)
    assert [o["status"] for o in progress["outcomes"]] == ["resolved"]
    [occurrence] = results["occurrences"]
    [change] = occurrence["changes"]
    assert change["path"] == SERVICE
    assert "weight * 2.5 + 10" in change["before"]
    assert "weight * 2.5 + BASE_SHIPPING" in change["after"]


def test_request_becomes_a_run_of_the_file(monkeypatch):
    calls = []

    def run_file(*args, **kwargs):
        calls.append((args, kwargs))
        return SUMMARY

    monkeypatch.setattr(jobs, "run_file", run_file)
    request = RefactorRequest(
        repo_path="repo",
        target_file=SERVICE,
        occurrence_ids=[TEN],
        temperature=0.3,
        python="py.exe",
    )
    on_update = print
    assert jobs.run_request(request, on_update) == SUMMARY
    (repo, target, smell_types, config), options = calls[0]
    assert (repo, target, smell_types) == ("repo", SERVICE, None)
    assert (config.temperature, config.python) == (0.3, "py.exe")
    assert options == {"occurrence_ids": [TEN], "on_update": on_update}

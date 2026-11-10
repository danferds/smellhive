import json
import subprocess
import sys
import threading
import time
from pathlib import Path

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
        ("Raciocinando", None),  # o nó começou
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
    assert progress["stage"] == "Raciocinando"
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
        no_python = post(client, smelly_repo, python=str(tmp_path / "python.exe"))
        assert no_python.status_code == 400
        assert "O Python do ambiente virtual não existe" in no_python.json()["detail"]
        body = {"repo_path": str(smelly_repo), "target_file": SERVICE}
        body["python"] = str(tmp_path / "python.exe")
        assert client.post("/analysis", json=body).status_code == 400
        assert client.get("/refactor/nada").status_code == 404
        assert client.get("/refactor/nada/results").status_code == 404
        assert client.get("/refactor/nada/attempts").status_code == 404
        assert (
            client.get("/files", params={"repo_path": str(tmp_path)}).status_code == 400
        )
    assert runner.requests == []


def test_refactor_is_refused_with_uncommitted_python_changes(smelly_repo):
    service = smelly_repo / SERVICE
    service.write_text("# mudou\n" + service.read_text("utf-8"), "utf-8")
    runner = FakeRunner()
    with TestClient(create_app(runner)) as client:
        response = post(client, smelly_repo)
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "O repositório tem mudanças sem commit em arquivos Python "
        "(orders/service.py). A refatoração parte do último commit; faça o commit "
        "antes de refatorar."
    )
    assert runner.requests == []


def test_lists_the_python_files_of_the_repository(smelly_repo):
    with TestClient(create_app(FakeRunner())) as client:
        files = client.get("/files", params={"repo_path": str(smelly_repo)}).json()
    assert {SERVICE, "orders/checkout.py", "tests/test_service.py"} <= set(
        files["files"]
    )


def test_folders_can_be_browsed_to_choose_the_repository(smelly_repo, tmp_path):
    with TestClient(create_app(FakeRunner())) as client:
        roots = client.get("/folders").json()
        parent = client.get("/folders", params={"path": str(tmp_path)}).json()
        repo = client.get("/folders", params={"path": str(smelly_repo)}).json()
        missing = client.get("/folders", params={"path": str(tmp_path / "nada")})
    assert Path.home().as_posix() in [f["path"] for f in roots["folders"]]
    assert roots["path"] is None
    entry = {"name": "repo", "path": smelly_repo.resolve().as_posix(), "is_repo": True}
    assert entry in parent["folders"]
    assert (parent["is_repo"], repo["is_repo"]) == (False, True)
    assert repo["parent"] == tmp_path.resolve().as_posix()
    names = [f["name"] for f in repo["folders"]]
    assert "orders" in names and ".git" not in names
    assert missing.status_code == 400


@pytest.mark.skipif(sys.platform != "win32", reason="atributos de pasta do Windows")
def test_hidden_and_system_folders_are_not_listed(tmp_path):
    (tmp_path / "projeto").mkdir()
    hidden = tmp_path / "Meus Documentos"
    hidden.mkdir()
    subprocess.run(["attrib", "+h", "+s", str(hidden)], check=True)
    with TestClient(create_app(FakeRunner())) as client:
        listed = client.get("/folders", params={"path": str(tmp_path)}).json()
    assert [f["name"] for f in listed["folders"]] == ["projeto"]


def test_lists_the_agent_of_each_smell_type():
    with TestClient(create_app(FakeRunner())) as client:
        agents = client.get("/agents").json()
    assert len(agents) == 11
    assert {"smell_type": "Magic number", "agent": "MagicNumberAgent"} in agents


def test_interface_is_served_at_the_root():
    with TestClient(create_app(FakeRunner())) as client:
        page = client.get("/")
        script = client.get("/editor/monaco.js")
        docs = client.get("/docs")
    assert page.status_code == 200 and "<title>py-smell-agents</title>" in page.text
    assert script.status_code == 200 and "monaco" in script.text
    assert script.headers["cache-control"] == "no-cache"
    assert docs.status_code == 200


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
    assert analysis["tests"]["problem"] is None
    assert analysis["tests"]["uncollected"] == []
    assert analysis["uncommitted"] is None
    # a ordem do supervisor: smells locais primeiro, extração de método por último
    order = analysis["order"]
    assert sorted(order) == sorted(o["occurrence_id"] for o in analysis["occurrences"])
    last = ["Complex method:discount_rate:74", "Long method:build_report:93"]
    assert order[-2:] == last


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
        attempts = client.get(f"/refactor/{job_id}/attempts").json()
        other = client.get(
            f"/refactor/{job_id}/attempts", params={"occurrence_id": "outra"}
        ).json()

    progress = job["progress"]
    assert job["summary"]["status"] == "complete"
    assert progress["branch"] == "refactor/orders.service/run-1"
    assert (progress["total"], progress["current"]) == (1, None)
    assert (progress["attempts"], progress["stage"]) == (1, None)
    assert [o["status"] for o in progress["outcomes"]] == ["resolved"]
    [attempt] = attempts
    assert (attempt["occurrence_id"], attempt["attempt"]) == (TEN, 1)
    assert attempt["reason"] is None
    assert attempt["output"]["edits"][1]["new_code"] == "weight * 2.5 + BASE_SHIPPING"
    assert other == []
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


def write_run(directory, summary, **files):
    """Grava os arquivos de uma execução: summary e, por nome, os outros."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "summary_run-1.json").write_text(json.dumps(summary), "utf-8")
    for name, content in files.items():
        if isinstance(content, list):
            content = "".join(json.dumps(item) + "\n" for item in content)
        elif not isinstance(content, str):
            content = json.dumps(content)
        (directory / name).write_text(content, "utf-8")


def test_runs_of_the_experiment_are_listed_and_detailed(tmp_path):
    runs = tmp_path / "runs"
    module = Path("problemtools") / "problemtools.config"
    base = {"target_file": "problemtools/config.py", "occurrence_ids": [TEN, "B"]}
    write_run(
        runs / "piloto" / "qwen" / "multiagente" / module,
        {
            **base,
            "status": "complete",
            "finished_at": "x",
            "started_at": "2026-11-06T17:00:00Z",
            "outcomes": {"resolved": 1},
            "model": "qwen",
            "duration_s": 12.5,
        },
        **{
            "occurrence_outcomes_run-1.jsonl": [
                {"occurrence_id": TEN, "status": "resolved"}
            ],
            "attempts_run-1.jsonl": [{"occurrence_id": TEN, "attempt": 1}],
            "smells_detected_run-1.json": {
                "occurrences": [{"occurrence_id": i} for i in (TEN, "B", "C")]
            },
        },
    )
    write_run(
        runs / "piloto" / "qwen" / "opencode" / module,
        {**base, "status": "incomplete", "started_at": "2026-11-06T18:00:00Z"},
        **{"prompt_run-1.md": "Refactor the file", "opencode_run-1.log": "fim do log"},
    )
    write_run(
        runs / "hotel-demo" / "hotel.pricing",
        {"status": "complete", "finished_at": "x", "started_at": "2026-11-05T10:00Z"},
    )

    with TestClient(create_app(FakeRunner(), runs_dir=runs)) as client:
        listing = client.get("/runs").json()
        assert [(r["group"], r["status"]) for r in listing] == [
            ("piloto/qwen", "complete"),
            ("", "complete"),
        ]
        ours = listing[0]
        assert ours["id"] == f"piloto/qwen/multiagente/{module.as_posix()}/run-1"
        assert (ours["done"], ours["total"]) == (1, 2)
        assert ours["module"] == "problemtools.config"

        detail = client.get("/runs/detail", params={"id": ours["id"]}).json()
        assert [o["occurrence_id"] for o in detail["occurrences"]] == [TEN, "B"]
        assert detail["attempts"] == [{"occurrence_id": TEN, "attempt": 1}]

        theirs = f"piloto/qwen/opencode/{module.as_posix()}/run-1"
        assert client.get("/runs/detail", params={"id": theirs}).status_code == 404


def test_run_detail_stays_inside_runs(tmp_path):
    with TestClient(create_app(FakeRunner(), runs_dir=tmp_path)) as client:
        for bad in ("../../etc/run-1", "x/run-abc"):
            assert client.get("/runs/detail", params={"id": bad}).status_code == 400
        missing = client.get("/runs/detail", params={"id": "nada/run-1"})
        assert missing.status_code == 404

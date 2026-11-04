"""Fila dos pedidos. Eles rodam um por vez, na ordem de chegada."""

import sys
import traceback
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from py_smell_agents.api.models import Job, Progress, RefactorRequest
from py_smell_agents.contracts import AttemptRecord, RunSummary
from py_smell_agents.graph import RunConfig, run_file

OnUpdate = Callable[[str, dict | None], None]
Runner = Callable[[RefactorRequest, OnUpdate], RunSummary]

LIFECYCLE = {
    "Baseline",
    "Raciocinando",
    "Aplicando",
    "Validando",
    "Restaurando",
    "Revertendo",
    "Resolvida",
    "NaoResolvida",
}


def run_request(request: RefactorRequest, on_update: OnUpdate) -> RunSummary:
    config = RunConfig(
        temperature=request.temperature, python=request.python or sys.executable
    )
    return run_file(
        request.repo_path,
        request.target_file,
        request.smell_types,
        config,
        occurrence_ids=request.occurrence_ids,
        on_update=on_update,
    )


class JobQueue:
    def __init__(self, runner: Runner = run_request):
        self.runner = runner
        self.jobs: dict[str, Job] = {}
        self.attempts: dict[str, list[AttemptRecord]] = {}
        self.executor = ThreadPoolExecutor(max_workers=1)

    def submit(self, request: RefactorRequest) -> Job:
        """Põe o pedido na fila e devolve a situação inicial dele."""
        job = Job(job_id=uuid.uuid4().hex, request=request)
        self.jobs[job.job_id] = job
        self.attempts[job.job_id] = []
        queued = job.model_copy(deep=True)
        self.executor.submit(self._run, job)
        return queued

    def get(self, job_id: str) -> Job | None:
        job = self.jobs.get(job_id)
        return job.model_copy(deep=True) if job else None

    def attempts_of(self, job_id: str) -> list[AttemptRecord] | None:
        attempts = self.attempts.get(job_id)
        return list(attempts) if attempts is not None else None

    def shutdown(self) -> None:
        self.executor.shutdown(wait=False, cancel_futures=True)

    def _run(self, job: Job) -> None:
        def on_update(node: str, update: dict | None) -> None:
            advance(job.progress, node, update)
            if update and "last_attempt" in update:
                self.attempts[job.job_id].append(update["last_attempt"])

        job.status = "running"
        try:
            job.summary = self.runner(job.request, on_update)
            job.status = "finished"
        except Exception as e:
            traceback.print_exc()
            job.error = f"{type(e).__name__}: {e}"
            job.status = "failed"


def advance(progress: Progress, node: str, update: dict | None) -> None:
    """Atualiza o andamento com o nó do grafo que começou (update None) ou que
    acabou de terminar."""
    if update is None:
        if node in LIFECYCLE:
            progress.stage = node
        return
    match node:
        case "Preparando":
            progress.run_id = update["summary"].run_id
            progress.branch = update["summary"].branch
        case "SmellDetector" if "pending" in update:
            progress.total = len(update["pending"])
        case "RefactorSupervisor":
            tracked = update.get("occurrence")
            progress.current = tracked.original.occurrence_id if tracked else None
            progress.attempt = 0
            progress.stage = None
        case "Raciocinando":
            progress.attempt = update["attempt"]
        case "Ocorrencia":
            progress.current = None
            progress.stage = None
    if "last_attempt" in update:
        progress.attempts += 1
    if node in ("RefactorSupervisor", "Ocorrencia") and "outcomes" in update:
        progress.outcomes = list(update["outcomes"])

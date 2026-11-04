"""Fila dos pedidos. Eles rodam um por vez, na ordem de chegada."""

import sys
import traceback
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from py_smell_agents.api.models import Job, Progress, RefactorRequest
from py_smell_agents.contracts import RunSummary
from py_smell_agents.graph import RunConfig, run_file

OnUpdate = Callable[[str, dict], None]
Runner = Callable[[RefactorRequest, OnUpdate], RunSummary]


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
        self.executor = ThreadPoolExecutor(max_workers=1)

    def submit(self, request: RefactorRequest) -> Job:
        """Põe o pedido na fila e devolve a situação inicial dele."""
        job = Job(job_id=uuid.uuid4().hex, request=request)
        self.jobs[job.job_id] = job
        queued = job.model_copy(deep=True)
        self.executor.submit(self._run, job)
        return queued

    def get(self, job_id: str) -> Job | None:
        job = self.jobs.get(job_id)
        return job.model_copy(deep=True) if job else None

    def shutdown(self) -> None:
        self.executor.shutdown(wait=False, cancel_futures=True)

    def _run(self, job: Job) -> None:
        job.status = "running"
        try:
            job.summary = self.runner(
                job.request, lambda node, update: advance(job.progress, node, update)
            )
            job.status = "finished"
        except Exception as e:
            traceback.print_exc()
            job.error = f"{type(e).__name__}: {e}"
            job.status = "failed"


def advance(progress: Progress, node: str, update: dict) -> None:
    """Atualiza o andamento com o que o nó do grafo acabou de fazer."""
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
        case "Raciocinando":
            progress.attempt = update["attempt"]
        case "Ocorrencia":
            progress.current = None
    if node in ("RefactorSupervisor", "Ocorrencia") and "outcomes" in update:
        progress.outcomes = list(update["outcomes"])

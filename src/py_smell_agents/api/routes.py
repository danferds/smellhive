"""Rotas da API."""

from pathlib import Path

from fastapi import APIRouter, HTTPException

from py_smell_agents.api.analysis import analyze, uncommitted_problem
from py_smell_agents.api.environment import find_python
from py_smell_agents.api.folders import list_folders
from py_smell_agents.api.jobs import JobQueue
from py_smell_agents.api.models import (
    AgentInfo,
    Analysis,
    AnalysisRequest,
    FileList,
    FolderList,
    Job,
    PythonEnv,
    RefactorRequest,
    Results,
    RunDetail,
    RunInfo,
)
from py_smell_agents.api.results import results
from py_smell_agents.api.runs import list_runs, run_detail
from py_smell_agents.contracts import AttemptRecord
from py_smell_agents.project_index import python_files
from py_smell_agents.refactor_supervisor import AGENTS
from py_smell_agents.run_output import RUNS_DIR


def create_router(queue: JobQueue, runs_dir: Path = RUNS_DIR) -> APIRouter:
    router = APIRouter()

    @router.get("/runs")
    def runs() -> list[RunInfo]:
        """Execuções gravadas em runs/, inclusive as dos scripts do experimento."""
        return list_runs(runs_dir)

    @router.get("/runs/detail")
    def run(id: str) -> RunDetail:
        """Ocorrências, outcomes e tentativas de uma execução."""
        try:
            return run_detail(runs_dir, id)
        except ValueError:
            raise HTTPException(400, f"{id} não é uma execução de runs/.") from None
        except FileNotFoundError:
            raise HTTPException(404, f"Execução {id} não encontrada.") from None

    @router.get("/agents")
    def agents() -> list[AgentInfo]:
        """O agente especializado de cada tipo de smell."""
        return [AgentInfo(smell_type=t, agent=a.__name__) for t, a in AGENTS.items()]

    @router.get("/folders")
    def folders(path: str = "") -> FolderList:
        """Subpastas de um caminho; sem caminho, a pasta pessoal e os discos."""
        try:
            return list_folders(path)
        except (NotADirectoryError, FileNotFoundError):
            raise HTTPException(400, f"{path} não é uma pasta.") from None
        except PermissionError:
            raise HTTPException(403, f"Sem permissão para ler {path}.") from None

    @router.get("/files")
    def files(repo_path: str) -> FileList:
        """Arquivos Python do repositório."""
        repo = _repo(repo_path)
        found = [f.relative_to(repo).as_posix() for f in python_files(repo)]
        return FileList(repo_path=repo_path, files=found)

    @router.get("/python")
    def python(repo_path: str) -> PythonEnv:
        """O Python do ambiente virtual do repositório, se ele tiver o pytest."""
        return find_python(_repo(repo_path))

    @router.post("/analysis")
    def analysis(request: AnalysisRequest) -> Analysis:
        """Código, ocorrências do DPy e testes relacionados, antes da refatoração."""
        repo = _repo(request.repo_path)
        _target(repo, request.target_file)
        _python(request.python)
        return analyze(repo, request.target_file, request.python)

    @router.post("/refactor", status_code=202)
    def refactor(request: RefactorRequest) -> Job:
        """Põe o arquivo na fila e devolve o job_id."""
        repo = _repo(request.repo_path)
        _target(repo, request.target_file)
        _python(request.python)
        if problem := uncommitted_problem(repo):
            raise HTTPException(409, problem)
        return queue.submit(request)

    @router.get("/refactor/{job_id}")
    def status(job_id: str) -> Job:
        """Situação e andamento do pedido; o summary aparece quando ele termina."""
        return _job(queue, job_id)

    @router.get("/refactor/{job_id}/results")
    def job_results(job_id: str) -> Results:
        """Resultado de cada ocorrência e o código antes e depois das resolvidas."""
        job = _job(queue, job_id)
        if job.status in ("queued", "running"):
            raise HTTPException(409, f"O pedido {job_id} ainda não terminou.")
        return results(job)

    @router.get("/refactor/{job_id}/attempts")
    def attempts(job_id: str, occurrence_id: str | None = None) -> list[AttemptRecord]:
        """Tentativas já terminadas: plano, edições, ferramentas, motivo e erro."""
        found = queue.attempts_of(job_id)
        if found is None:
            raise HTTPException(404, f"Pedido {job_id} não encontrado.")
        return [a for a in found if occurrence_id in (None, a.occurrence_id)]

    return router


def _repo(repo_path: str) -> Path:
    repo = Path(repo_path).resolve()
    if not (repo / ".git").exists():
        raise HTTPException(400, f"{repo_path} não é um repositório git.")
    return repo


def _target(repo: Path, target_file: str) -> None:
    target = (repo / target_file).resolve()
    if not target.is_relative_to(repo) or not target.is_file():
        raise HTTPException(400, f"{target_file} não é um arquivo do repositório.")


def _python(python: str | None) -> None:
    if python and not Path(python).is_file():
        raise HTTPException(400, f"O Python do ambiente virtual não existe: {python}")


def _job(queue: JobQueue, job_id: str) -> Job:
    job = queue.get(job_id)
    if job is None:
        raise HTTPException(404, f"Pedido {job_id} não encontrado.")
    return job

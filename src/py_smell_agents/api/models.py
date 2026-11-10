"""Formato dos pedidos de refatoração e da situação deles."""

from typing import Literal

from pydantic import BaseModel

from py_smell_agents.contracts import (
    Occurrence,
    OccurrenceOutcome,
    RunSummary,
    SmellType,
)

JobStatus = Literal["queued", "running", "finished", "failed"]


class AgentInfo(BaseModel):
    smell_type: SmellType
    agent: str


class Folder(BaseModel):
    name: str
    path: str
    is_repo: bool


class FolderList(BaseModel):
    path: str | None = None  # None: pasta pessoal e discos
    parent: str | None = None
    is_repo: bool = False
    folders: list[Folder] = []


class PythonEnv(BaseModel):
    python: str | None = None  # None: nenhum ambiente que sirva para os testes
    message: str


class FileList(BaseModel):
    repo_path: str
    files: list[str]


class AnalysisRequest(BaseModel):
    repo_path: str
    target_file: str
    python: str | None = None  # interpretador do projeto alvo


class RelatedTests(BaseModel):
    files: list[str]
    outcomes: dict[str, str]  # teste -> passed, failed, error, skipped
    output: str
    problem: str | None = None  # por que a refatoração não seria validada
    uncollected: list[str] = []  # módulos de teste com erro de coleta


class Analysis(BaseModel):
    source: str
    occurrences: list[Occurrence]
    order: list[str]  # occurrence_ids na ordem em que o supervisor os processa
    tests: RelatedTests
    uncommitted: str | None = None  # aviso de arquivos Python sem commit


class RefactorRequest(BaseModel):
    repo_path: str
    target_file: str  # relativo à raiz do repositório
    smell_types: list[SmellType] | None = None
    occurrence_ids: list[str] | None = None
    temperature: float = 0.0
    python: str | None = None  # interpretador do projeto alvo


class Progress(BaseModel):
    run_id: str | None = None
    branch: str | None = None
    total: int = 0
    current: str | None = None  # occurrence_id em andamento
    attempt: int = 0
    stage: str | None = None  # nó do ciclo da ocorrência em andamento
    attempts: int = 0  # tentativas já terminadas, de todas as ocorrências
    outcomes: list[OccurrenceOutcome] = []


class Job(BaseModel):
    job_id: str
    status: JobStatus = "queued"
    request: RefactorRequest
    progress: Progress = Progress()
    summary: RunSummary | None = None
    error: str | None = None


class FileChange(BaseModel):
    path: str
    before: str
    after: str


class OccurrenceResult(BaseModel):
    outcome: OccurrenceOutcome
    changes: list[FileChange] = []  # só nas resolvidas


class Results(BaseModel):
    job_id: str
    summary: RunSummary | None
    occurrences: list[OccurrenceResult]


class RunInfo(BaseModel):
    """Uma execução do sistema multiagente gravada em runs/."""

    id: str  # pasta da execução, relativa a runs/, mais run-<n>
    group: str  # pasta do experimento antes da condição; vazio fora dele
    project: str
    module: str
    run: int
    target_file: str
    status: Literal["running", "complete", "incomplete"]
    outcomes: dict[str, int]
    done: int  # ocorrências já terminadas
    total: int | None  # ocorrências escolhidas; None: todas as dos tipos
    model: str
    started_at: str | None
    duration_s: float | None
    error: str | None


class RunDetail(BaseModel):
    info: RunInfo
    summary: dict
    occurrences: list[dict]
    outcomes: list[dict]
    attempts: list[dict]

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


class Analysis(BaseModel):
    source: str
    occurrences: list[Occurrence]
    tests: RelatedTests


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

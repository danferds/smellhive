"""Contrato comum dos 11 agentes de refatoração."""

from typing import Protocol

from pydantic import BaseModel

from py_smell_agents.analysis.structural_analyzer import ProjectStructure
from py_smell_agents.contracts import Occurrence, Reason, RefactoringOutput, TokenUsage


class PreviousAttempt(BaseModel):
    output: RefactoringOutput | None  # None se o agente não respondeu
    reason: Reason
    error: str


class AgentRequest(BaseModel):
    occurrence: Occurrence
    structure: ProjectStructure
    attempt: int
    previous: PreviousAttempt | None = None
    earlier: list[PreviousAttempt] = []  # tentativas antes da anterior, em ordem


class AgentResponse(BaseModel):
    output: RefactoringOutput | None = None  # None: sem resposta válida (ver error)
    error: str | None = None
    tokens: TokenUsage = TokenUsage()
    tool_calls: list[str] = []  # ferramentas de contexto chamadas, para o registro


class RefactoringAgent(Protocol):
    def refactor(self, request: AgentRequest) -> AgentResponse: ...

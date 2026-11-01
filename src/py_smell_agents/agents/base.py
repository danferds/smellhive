"""Contrato comum dos 11 agentes de refatoração.
"""

from typing import Protocol

from pydantic import BaseModel

from py_smell_agents.analysis.structural_analyzer import ProjectStructure
from py_smell_agents.contracts import Occurrence, Reason, RefactoringOutput, TokenUsage


class PreviousAttempt(BaseModel):
    output: RefactoringOutput
    reason: Reason
    error: str


class AgentRequest(BaseModel):
    occurrence: Occurrence
    structure: ProjectStructure
    attempt: int
    previous: PreviousAttempt | None = None


class AgentResponse(BaseModel):
    output: RefactoringOutput
    tokens: TokenUsage = TokenUsage()


class RefactoringAgent(Protocol):
    def refactor(self, request: AgentRequest) -> AgentResponse: ...

"""Common contract of the 11 refactoring agents."""

from typing import Protocol

from pydantic import BaseModel

from smellhive.analysis.structural_analyzer import ProjectStructure
from smellhive.contracts import Occurrence, Reason, RefactoringOutput, TokenUsage


class PreviousAttempt(BaseModel):
    output: RefactoringOutput | None  # None if the agent did not respond
    reason: Reason
    error: str


class AgentRequest(BaseModel):
    occurrence: Occurrence
    structure: ProjectStructure
    attempt: int
    previous: PreviousAttempt | None = None
    earlier: list[PreviousAttempt] = []  # attempts before the previous one, in order


class AgentResponse(BaseModel):
    output: RefactoringOutput | None = None  # None: no valid response (see error)
    error: str | None = None
    tokens: TokenUsage = TokenUsage()
    tool_calls: list[str] = []  # context tools called, for the records


class RefactoringAgent(Protocol):
    def refactor(self, request: AgentRequest) -> AgentResponse: ...

"""Data contracts shared by the nodes and the agents."""

import json
from datetime import UTC, datetime
from typing import Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_ATTEMPTS = 5

SmellType = Literal[
    "Complex conditional",
    "Complex method",
    "Empty catch block",
    "Long identifier",
    "Long Lambda Function",
    "Long message chain",
    "Long method",
    "Long parameter list",
    "Long statement",
    "Magic number",
    "Missing default",
]
SMELL_TYPES: tuple[str, ...] = get_args(SmellType)

Status = Literal["resolved", "unresolved", "skipped"]
RunStatus = Literal["complete", "incomplete"]
Reason = Literal[
    "tests_failed",
    "smell_not_removed",
    "syntax_error",
    "snippet_not_found",
    "tests_weakened",
    "no_output",  # the agent did not return a valid RefactoringOutput
    "removed_by_other_occurrence",
]


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Occurrence(BaseModel):
    """A smell occurrence detected by DPy in the target file."""

    model_config = ConfigDict(frozen=True)

    occurrence_id: str
    smell_type: SmellType
    file: str
    module: str
    class_name: str
    function_name: str
    line_start: int | None
    line_end: int | None
    details: str


class SmellReport(BaseModel):
    """Content of smells_detected_run-<n>.json."""

    run_id: str
    target_file: str
    detected_at: str = Field(default_factory=utc_now)
    counts: dict[str, int]
    occurrences: list[Occurrence]


class Edit(BaseModel):
    file: str = Field(description="Path of the file, relative to the repository root.")
    old_code: str = Field(
        description="Exact snippet of the current code to replace, copied verbatim "
        "with its indentation and without the line-number prefix of the listings "
        "(the '  32 | ' part)."
    )
    new_code: str = Field(description="Code that replaces old_code.")


class RefactoringOutput(BaseModel):
    """Your answer: a plan, the edits that remove the smell and a justification."""

    plan: str = Field(
        description="Reasoning written before the edits: what DPy reports and where, "
        "the refactoring to apply, other code that must change (callers, imports, "
        "tests) and why behavior is preserved."
    )
    edits: list[Edit] = Field(min_length=1, description="Edits to apply, in order.")
    justification: str = Field(
        description="One or two sentences on why the edits remove the smell and "
        "preserve behavior; used as the commit message."
    )

    @model_validator(mode="before")
    @classmethod
    def _edits_sent_as_text(cls, data):
        if not isinstance(data, dict) or not isinstance(data.get("edits"), str):
            return data
        text = data["edits"]
        for candidate in (text, '{"edits": ' + text):
            try:
                parsed = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, list):
                return data | {"edits": parsed}
            if isinstance(parsed, dict) and "edits" in parsed:
                return parsed | {k: v for k, v in data.items() if k != "edits"}
        return data


class TestSummary(BaseModel):
    __test__ = False

    selected: int = 0
    passed: int = 0
    failed: int = 0
    broken: int = 0


class TokenUsage(BaseModel):
    input: int = 0
    output: int = 0

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            input=self.input + other.input, output=self.output + other.output
        )


class AttemptRecord(BaseModel):
    """A line of attempts_run-<n>.jsonl: the agent's response in one attempt."""

    run_id: str
    occurrence_id: str
    attempt: int
    reason: Reason | None = None  # None = successful attempt
    error: str | None = None
    output: RefactoringOutput | None = None  # None if the agent did not respond
    tool_calls: list[str] = []
    tokens: TokenUsage = TokenUsage()
    timestamp: str = Field(default_factory=utc_now)

    def to_json_line(self) -> str:
        return self.model_dump_json(exclude_none=True)


class OccurrenceOutcome(BaseModel):
    """A line of occurrence_outcomes.jsonl."""

    run_id: str
    target_file: str
    occurrence_id: str
    smell_type: SmellType
    function_name: str
    line: int | None  # from the initial detection; it may have shifted
    status: Status
    attempts: int = Field(ge=0, le=MAX_ATTEMPTS)
    attempt_reasons: list[Reason | None] = []  # None = successful attempt
    reason: Reason | None = None
    last_error: str | None = None
    removed_by: str | None = None
    syntax_ok: bool | None = None
    smell_removed: bool | None = None
    tests_ok: bool | None = None
    smells_introduced: dict[str, int] = {}
    files_changed: list[str] = []
    tests: TestSummary | None = None
    tokens: TokenUsage = TokenUsage()
    duration_s: float = 0.0
    model: str
    temperature: float
    timestamp: str = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def _check_status(self) -> Self:
        if len(self.attempt_reasons) != self.attempts:
            raise ValueError("attempt_reasons must have one item per attempt")
        if self.status == "resolved":
            if self.reason or not self.attempts or self.attempt_reasons[-1]:
                raise ValueError("resolved requires success in the last attempt")
        elif self.status == "unresolved":
            if self.attempts != MAX_ATTEMPTS or self.reason is None:
                raise ValueError("unresolved requires all the attempts and a reason")
        elif self.attempts or self.reason != "removed_by_other_occurrence":
            raise ValueError(
                "skipped requires 0 attempts and removed_by_other_occurrence"
            )
        return self

    def to_json_line(self) -> str:
        return self.model_dump_json(exclude_none=True)


class RunSummary(BaseModel):
    """Content of summary_run-<n>.json. It is written at the start as incomplete and
    only becomes complete if the run ends without an error."""

    run_id: str
    target_file: str
    branch: str
    base_commit: str | None = None  # commit the run started from
    status: RunStatus = "incomplete"
    error: str | None = None
    smell_types: list[SmellType]  # types processed in this run
    occurrence_ids: list[str] | None = None  # None: all of these types
    model: str
    provider: str | None = None
    reasoning_effort: str | None = None
    max_tokens: int | None = None
    temperature: float
    outcomes: dict[str, int] = {}  # occurrences by status
    uncollected_tests: list[str] = []  # test modules with initial collection errors
    tokens: TokenUsage = TokenUsage()
    started_at: str = Field(default_factory=utc_now)
    finished_at: str | None = None
    duration_s: float | None = None

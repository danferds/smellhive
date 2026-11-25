import json

import pytest
from pydantic import ValidationError

from smellhive.contracts import (
    MAX_ATTEMPTS,
    OccurrenceOutcome,
    RefactoringOutput,
    TestSummary,
    TokenUsage,
)

COMMON = {
    "run_id": "2026-10-31T08:20:11Z_a3f9",
    "target_file": "orders/service.py",
    "model": "openai/gpt-oss-20b",
    "temperature": 0.0,
}


def resolved(**overrides):
    fields = {
        **COMMON,
        "occurrence_id": "Long method:build_report:93",
        "smell_type": "Long method",
        "function_name": "build_report",
        "line": 92,
        "status": "resolved",
        "attempts": 2,
        "attempt_reasons": ["tests_failed", None],
        "syntax_ok": True,
        "smell_removed": True,
        "tests_ok": True,
        "smells_introduced": {"Long parameter list": 1},
        "files_changed": ["orders/service.py"],
        "tests": TestSummary(selected=14, passed=14),
        "tokens": TokenUsage(input=9120, output=1480),
        "duration_s": 38.4,
    }
    return OccurrenceOutcome(**(fields | overrides))


def test_resolved_outcome_serializes_to_one_json_line():
    line = resolved().to_json_line()
    assert "\n" not in line
    data = json.loads(line)
    assert data["attempt_reasons"] == ["tests_failed", None]
    assert data["tests"] == {"selected": 14, "passed": 14, "failed": 0, "broken": 0}
    assert "reason" not in data and "removed_by" not in data
    assert data["timestamp"].endswith("Z")


def test_skipped_outcome_omits_validation_fields():
    outcome = OccurrenceOutcome(
        **COMMON,
        occurrence_id="Magic number:shipping_cost:32:10",
        smell_type="Magic number",
        function_name="shipping_cost",
        line=32,
        status="skipped",
        attempts=0,
        reason="removed_by_other_occurrence",
        removed_by="Long statement:shipping_cost:32",
    )
    data = json.loads(outcome.to_json_line())
    assert data["removed_by"] == "Long statement:shipping_cost:32"
    assert data["tokens"] == {"input": 0, "output": 0}
    assert not {"syntax_ok", "smell_removed", "tests_ok", "tests"} & data.keys()


def test_unresolved_outcome_requires_all_attempts():
    reasons = ["snippet_not_found"] + ["tests_failed"] * (MAX_ATTEMPTS - 1)
    outcome = resolved(
        status="unresolved",
        attempts=MAX_ATTEMPTS,
        attempt_reasons=reasons,
        reason="tests_failed",
        last_error="AssertionError",
        tests_ok=False,
        files_changed=[],
    )
    assert outcome.reason == "tests_failed"
    with pytest.raises(ValidationError):
        resolved(status="unresolved", reason="tests_failed")


@pytest.mark.parametrize(
    "overrides",
    [
        {"attempt_reasons": [None]},  # fewer reasons than attempts
        {"attempt_reasons": ["tests_failed", "tests_failed"]},  # the last one failed
        {"reason": "tests_failed"},
        {"attempts": MAX_ATTEMPTS + 1},
        {"smell_type": "LongMethod"},  # the names are DPy's
        {"status": "skipped"},
    ],
)
def test_inconsistent_outcomes_are_rejected(overrides):
    with pytest.raises(ValidationError):
        resolved(**overrides)


def test_refactoring_output_requires_a_plan_and_an_edit():
    data = {
        "plan": "replace 42 with N",
        "edits": [{"file": "a.py", "old_code": "x = 42", "new_code": "x = N"}],
        "justification": "named constant",
    }
    assert RefactoringOutput.model_validate(data).edits[0].new_code == "x = N"
    with pytest.raises(ValidationError):
        RefactoringOutput.model_validate(data | {"edits": []})
    with pytest.raises(ValidationError):
        RefactoringOutput.model_validate(data | {"plan": None})


EDITS = [{"file": "a.py", "old_code": "x = 42", "new_code": "x = N"}]


def test_edits_sent_as_text_are_converted_back():
    data = {"plan": "p", "edits": json.dumps(EDITS), "justification": "j"}
    assert RefactoringOutput.model_validate(data).edits[0].new_code == "x = N"


def test_justification_inside_the_edits_text_is_recovered():
    text = json.dumps(EDITS, indent=2) + ',\n  "justification": "constant"\n}'
    output = RefactoringOutput.model_validate({"plan": "p", "edits": text})
    assert output.edits[0].old_code == "x = 42"
    assert output.justification == "constant"


def test_edits_text_that_is_not_json_is_rejected():
    with pytest.raises(ValidationError):
        RefactoringOutput.model_validate(
            {"plan": "p", "edits": "replace 42 with N", "justification": "j"}
        )


def test_plan_comes_before_the_edits_in_the_schema():
    # the model generates the fields in this order: it reasons before editing
    fields = list(RefactoringOutput.model_json_schema()["properties"])
    assert fields == ["plan", "edits", "justification"]

from helpers import SERVICE

from py_smell_agents.contracts import AttemptRecord, OccurrenceOutcome, RunSummary
from py_smell_agents.run_output import RunOutput, patch_name
from py_smell_agents.workspace_manager import WorkspaceManager


def test_paths_follow_project_module_and_run(smelly_repo, tmp_path):
    with WorkspaceManager.create(smelly_repo, SERVICE) as workspace:
        output = RunOutput.for_workspace(workspace, tmp_path / "runs")
    assert output.run_id == "repo/orders.service/run-1"
    base = tmp_path / "runs" / "repo" / "orders.service"
    assert output.smells_path == base / "smells_detected_run-1.json"
    assert output.outcomes_path == base / "occurrence_outcomes_run-1.jsonl"
    assert output.attempts_path == base / "attempts_run-1.jsonl"
    assert output.diffs_dir == base / "diffs_run-1"
    assert output.summary_path == base / "summary_run-1.json"


def test_patch_name_is_valid_on_windows():
    assert patch_name("Magic number:shipping_cost:32:10") == (
        "Magic number_shipping_cost_32_10"
    )
    assert patch_name("Long statement:<module>:1#2") == "Long statement__module__1#2"


def test_outcomes_are_appended_and_reset_clears_old_results(tmp_path):
    output = RunOutput("p/m/run-1", tmp_path / "p" / "m", 1)
    outcome = OccurrenceOutcome(
        run_id=output.run_id,
        target_file=SERVICE,
        occurrence_id="Magic number:shipping_cost:32:10",
        smell_type="Magic number",
        function_name="shipping_cost",
        line=32,
        status="skipped",
        attempts=0,
        reason="removed_by_other_occurrence",
        removed_by="Long statement:shipping_cost:32",
        model="m",
        temperature=0.0,
    )
    attempt = AttemptRecord(
        run_id=output.run_id,
        occurrence_id=outcome.occurrence_id,
        attempt=1,
        reason="no_output",
        error="No valid RefactoringOutput was returned.",
    )
    summary = RunSummary(
        run_id=output.run_id,
        target_file=SERVICE,
        branch="refactor/m/run-1",
        smell_types=["Magic number"],
        model="m",
        temperature=0.0,
    )
    output.append_outcome(outcome)
    output.append_outcome(outcome)
    output.append_attempt(attempt)
    output.write_patch(outcome.occurrence_id, "diff\n")
    output.write_summary(summary)
    assert len(output.outcomes_path.read_text("utf-8").splitlines()) == 2
    assert output.attempts_path.read_text("utf-8") == attempt.to_json_line() + "\n"
    assert (output.diffs_dir / "Magic number_shipping_cost_32_10.patch").exists()
    saved = RunSummary.model_validate_json(output.summary_path.read_text("utf-8"))
    assert saved.status == "incomplete"  # até a execução terminar

    output.reset()
    assert not output.outcomes_path.exists()
    assert not output.attempts_path.exists()
    assert not output.summary_path.exists()
    assert not output.diffs_dir.exists()

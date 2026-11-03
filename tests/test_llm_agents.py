"""Testes com o LLM configurado no .env. Gastam tokens, então só rodam com
`uv run pytest -m llm` (com -s, mostram as tentativas)."""

import os
import sys

import pytest
from helpers import SERVICE

from py_smell_agents.analysis.smell_detector import detect_occurrences, dpy_path
from py_smell_agents.analysis.structural_analyzer import analyze_structure
from py_smell_agents.config import get_llm
from py_smell_agents.graph import RunConfig, run_file
from py_smell_agents.occurrence_lifecycle import LifecycleContext, run_occurrence
from py_smell_agents.refactor_supervisor import AGENTS
from py_smell_agents.run_output import RunOutput, patch_name

pytestmark = [
    pytest.mark.llm,
    pytest.mark.skipif(not dpy_path().exists(), reason="DPy não instalado"),
    pytest.mark.skipif(not os.getenv("LLM_MODEL"), reason="LLM não configurado"),
]

SAMPLE_OCCURRENCES = [
    "Long parameter list:create_invoice:13",
    "Long identifier:items_subtotal:22",
    "Magic number:shipping_cost:32:10",
    "Magic number:shipping_cost:32:2.5",
    "Empty catch block:parse_quantity:38",
    "Missing default:status_label:43",
    "Complex conditional:has_free_shipping:55",
    "Long Lambda Function:sort_items:61",
    "Long message chain:customer_region:66",
    "Long statement:format_summary:71",
    "Complex method:discount_rate:74",
    "Long method:build_report:93",
]


@pytest.mark.parametrize("occurrence_id", SAMPLE_OCCURRENCES)
def test_agent_resolves_occurrence(workspace, tmp_path, occurrence_id):
    smells = detect_occurrences(workspace.path, SERVICE)
    occurrence = next(o for o in smells if o.occurrence_id == occurrence_id)
    llm = get_llm(temperature=0.0)
    output = RunOutput.for_workspace(workspace, tmp_path / "runs")
    context = LifecycleContext(
        workspace=workspace,
        agent=AGENTS[occurrence.smell_type](llm, workspace.path),
        output=output,
        structure=analyze_structure(workspace.path, SERVICE),
        model=llm.model_name,
        temperature=llm.temperature,
    )
    state = run_occurrence(occurrence, smells, context)

    show(output.attempts_path.read_text("utf-8"))
    show(state["outcome"].to_json_line())
    patch = output.diffs_dir / f"{patch_name(occurrence_id)}.patch"
    if patch.exists():
        show(patch.read_text("utf-8"))
    assert state["outcome"].status == "resolved", state["outcome"].last_error


def test_run_file_resolves_the_magic_numbers(smelly_repo, tmp_path):
    runs = tmp_path / "runs"
    config = RunConfig(runs_dir=str(runs))
    summary = run_file(smelly_repo, SERVICE, ["Magic number"], config)

    results = runs / "repo" / "orders.service"
    show((results / "attempts_run-1.jsonl").read_text("utf-8"))
    show(summary.model_dump_json(indent=2))
    assert summary.status == "complete", summary.error
    assert "unresolved" not in summary.outcomes


def show(text):
    encoding = sys.stdout.encoding or "utf-8"
    print(text.encode(encoding, "backslashreplace").decode(encoding))

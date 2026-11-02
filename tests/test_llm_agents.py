"""Testes com o LLM configurado no .env. Gastam tokens, então só rodam com
`uv run pytest -m llm` (com -s, mostram as tentativas)."""

import os
import sys

import pytest
from helpers import SERVICE

from py_smell_agents.agents.magic_number import MagicNumberAgent
from py_smell_agents.analysis.smell_detector import detect_occurrences, dpy_path
from py_smell_agents.analysis.structural_analyzer import analyze_structure
from py_smell_agents.config import get_llm
from py_smell_agents.occurrence_lifecycle import LifecycleContext, run_occurrence
from py_smell_agents.run_output import RunOutput

pytestmark = [
    pytest.mark.llm,
    pytest.mark.skipif(not dpy_path().exists(), reason="DPy não instalado"),
    pytest.mark.skipif(not os.getenv("LLM_MODEL"), reason="LLM não configurado"),
]


@pytest.mark.parametrize(
    "occurrence_id",
    ["Magic number:shipping_cost:32:10", "Magic number:shipping_cost:32:2.5"],
)
def test_magic_number_agent_resolves_occurrence(workspace, tmp_path, occurrence_id):
    smells = detect_occurrences(workspace.path, SERVICE)
    occurrence = next(o for o in smells if o.occurrence_id == occurrence_id)
    llm = get_llm(temperature=0.0)
    output = RunOutput.for_workspace(workspace, tmp_path / "runs")
    context = LifecycleContext(
        workspace=workspace,
        agent=MagicNumberAgent(llm, workspace.path),
        output=output,
        structure=analyze_structure(workspace.path, SERVICE),
        model=llm.model_name,
        temperature=llm.temperature,
    )
    state = run_occurrence(occurrence, smells, context)

    show(output.attempts_path.read_text("utf-8"))
    show(state["outcome"].to_json_line())
    assert state["outcome"].status == "resolved", state["outcome"].last_error


def show(text):
    encoding = sys.stdout.encoding or "utf-8"
    print(text.encode(encoding, "backslashreplace").decode(encoding))

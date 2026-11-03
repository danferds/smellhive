"""O exemplo de cada prompt (few-shot) precisa ser uma refatoração correta: ele
passa pela mesma validação das respostas dos agentes."""

import pytest
from conftest import git, git_commit

from py_smell_agents.analysis.smell_detector import detect_occurrences, dpy_path
from py_smell_agents.contracts import SMELL_TYPES
from py_smell_agents.refactor_supervisor import AGENTS
from py_smell_agents.transformation.apply_refactoring import apply_refactoring
from py_smell_agents.transformation.targeted_test_runner import TestBaseline
from py_smell_agents.transformation.validation import validate
from py_smell_agents.workspace_manager import WorkspaceManager

pytestmark = pytest.mark.skipif(not dpy_path().exists(), reason="DPy não instalado")


def test_every_smell_type_has_an_agent():
    assert sorted(AGENTS) == sorted(SMELL_TYPES)


@pytest.mark.parametrize("agent", AGENTS.values(), ids=lambda agent: agent.__name__)
def test_example_is_a_valid_refactoring(agent, tmp_path):
    example = agent.prompt.example
    occurrence = example.occurrence
    assert occurrence.smell_type == agent.prompt.smell_type
    repo = example.write(tmp_path / "example")
    git(repo, "init", "-q")
    git_commit(repo, "exemplo")

    with WorkspaceManager.create(repo, occurrence.file) as workspace:
        before = detect_occurrences(workspace.path, occurrence.file)
        assert occurrence in before
        baseline = TestBaseline.for_target(workspace, occurrence.file)
        applied = apply_refactoring(workspace.path, example.output, occurrence)
        assert applied.applied, applied.error
        result = validate(
            workspace, occurrence, before, applied.files_changed, baseline
        )

    assert result.success, result.error
    assert result.smells_introduced == {}
    assert result.tests.passed == result.tests.selected > 0

import pytest
from conftest import git_commit
from helpers import (
    BASE_CONSTANT,
    LONG_PARAMS,
    MAGIC_10,
    MAGIC_FIX,
    RENAME_PARAM,
    SERVICE,
    refactoring,
)

from py_smell_agents.analysis.smell_detector import detect_occurrences, dpy_path
from py_smell_agents.contracts import TestSummary
from py_smell_agents.transformation.apply_refactoring import apply_refactoring
from py_smell_agents.transformation.revert_refactoring import revert_refactoring
from py_smell_agents.transformation.targeted_test_runner import TestBaseline
from py_smell_agents.transformation.validation import check_syntax, validate
from py_smell_agents.workspace_manager import WorkspaceManager

pytestmark = pytest.mark.skipif(not dpy_path().exists(), reason="DPy não instalado")

MODELS = "orders/models.py"


def attempt(workspace, occurrence, *edits):
    """Uma tentativa completa: baseline, aplicação e validação."""
    before = detect_occurrences(workspace.path, SERVICE)
    baseline = TestBaseline.for_target(workspace, SERVICE)
    applied = apply_refactoring(workspace.path, refactoring(*edits), occurrence)
    assert applied.applied, applied.error
    return validate(workspace, occurrence, before, applied.files_changed, baseline)


def test_successful_refactoring_is_committed(workspace):
    result = attempt(workspace, MAGIC_10, BASE_CONSTANT, MAGIC_FIX)
    assert result.success
    assert (result.syntax_ok, result.smell_removed, result.tests_ok) == (True,) * 3
    assert result.tests == TestSummary(selected=18, passed=18, failed=0, broken=0)

    base = workspace.head()
    workspace.commit("Magic number:shipping_cost:32:10", [SERVICE])
    assert "+BASE_SHIPPING = 10" in workspace.diff(base)


def test_broken_tests_fail_and_revert_restores_files(workspace):
    original = (workspace.path / SERVICE).read_bytes()
    behavior_change = (SERVICE, "CENTS = 2\n", "CENTS = 2\nBASE_SHIPPING = 12\n")
    result = attempt(workspace, MAGIC_10, behavior_change, MAGIC_FIX)

    assert result.reason == "tests_failed"
    assert (result.smell_removed, result.tests_ok) == (True, False)
    assert result.tests.broken == 2
    assert "tests.test_service::test_shipping_cost[2-15.0]" in result.error
    assert "tests.test_checkout::test_checkout_pays_shipping" in result.error

    assert revert_refactoring(workspace) == [SERVICE]
    assert (workspace.path / SERVICE).read_bytes() == original


def test_syntax_error(workspace):
    broken = (SERVICE, "weight * 2.5 + 10", "weight * (2.5 + 10")
    result = attempt(workspace, MAGIC_10, broken)
    assert result.reason == "syntax_error"
    assert not result.syntax_ok
    assert result.smell_removed is None and result.tests is None
    assert result.error.startswith("orders/service.py, line 32: '(' was never closed")


def test_smell_not_removed(workspace):
    result = attempt(workspace, LONG_PARAMS, *RENAME_PARAM)
    assert result.reason == "smell_not_removed"
    assert (result.smell_removed, result.tests_ok) == (False, True)
    assert result.error == (
        "DPy still reports the smell: create_invoice has 6 parameters, "
        "exceeding the max of 5."
    )


def test_smell_moved_to_another_function_fails_and_says_so(workspace):
    helper = "def _base():\n    return 10\n\n\ndef shipping_cost(weight):"
    result = attempt(
        workspace,
        MAGIC_10,
        (SERVICE, "def shipping_cost(weight):", helper),
        (SERVICE, "weight * 2.5 + 10", "weight * 2.5 + _base()"),
    )
    assert result.reason == "smell_not_removed"
    assert result.error.startswith(
        "The smell was moved, not removed. DPy now reports: "
        "Magic number 10 used in _base."
    )


def test_check_syntax_rejects_what_python_rejects(tmp_path):
    (tmp_path / "a.py").write_text("return 1\n", "utf-8")
    assert check_syntax(tmp_path, ["a.py"]) == (
        "a.py, line 1: 'return' outside function\n    return 1"
    )


@pytest.fixture
def repo_with_model_tests(smelly_repo):
    """Testes que dependem só de models.py: ficam fora do baseline inicial."""
    (smelly_repo / "tests" / "test_models.py").write_text(
        "from tests.factories import make_order\n\n\n"
        "def test_order_total():\n"
        "    assert make_order().total == 30.0\n\n\n"
        "def test_known_bug():\n"
        "    assert make_order().total == 0\n",
        "utf-8",
    )
    git_commit(smelly_repo, "testes de models")
    return smelly_repo


def test_tests_of_other_changed_files_get_a_baseline(repo_with_model_tests):
    harmless = (MODELS, '    currency: str = "BRL"', '    currency: str = "B" "RL"')
    with WorkspaceManager.create(repo_with_model_tests, SERVICE) as workspace:
        result = attempt(workspace, MAGIC_10, BASE_CONSTANT, MAGIC_FIX, harmless)
    # test_known_bug já falhava antes, então não conta como quebrado
    assert result.success, result.error
    assert result.tests == TestSummary(selected=20, passed=19, failed=1, broken=0)


def test_new_test_file_does_not_hide_the_baseline_of_the_others(
    repo_with_model_tests,
):
    with WorkspaceManager.create(repo_with_model_tests, SERVICE) as workspace:
        tests = workspace.path / "tests"
        (tests / "test_new.py").write_text("def test_new():\n    assert True\n")
        baseline = TestBaseline(workspace)
        baseline.ensure([tests / "test_models.py", tests / "test_new.py"])
    assert baseline.outcomes["tests.test_models::test_order_total"] == "passed"


def test_breaking_tests_of_other_changed_files_is_detected(repo_with_model_tests):
    breaking = (MODELS, "item.price * item.quantity", "item.price")
    with WorkspaceManager.create(repo_with_model_tests, SERVICE) as workspace:
        result = attempt(workspace, MAGIC_10, BASE_CONSTANT, MAGIC_FIX, breaking)
    assert result.reason == "tests_failed"
    assert "tests.test_models::test_order_total" in result.error

from helpers import MAGIC_10, MAGIC_FIX, SERVICE, occurrence, refactoring

from py_smell_agents.agents.base import AgentRequest, PreviousAttempt
from py_smell_agents.agents.magic_number import MagicNumberAgent
from py_smell_agents.agents.prompts import render_request, system_prompt
from py_smell_agents.analysis.structural_analyzer import analyze_structure
from py_smell_agents.context_tools import CodeContext


def render(project, occurrence=MAGIC_10, attempt=1, previous=None):
    request = AgentRequest(
        occurrence=occurrence,
        structure=analyze_structure(project, SERVICE),
        attempt=attempt,
        previous=previous,
    )
    return render_request(request, CodeContext(project))


def test_request_shows_occurrence_and_its_context(smelly_copy):
    text = render(smelly_copy)
    assert "- DPy: Magic number 10 used in shipping_cost." in text
    assert "- scope: shipping_cost\n- line: 32" in text
    assert "  29 | def shipping_cost(weight):" in text
    assert "  32 |     return weight * 2.5 + 10" in text
    assert "  10 | CENTS = 2" in text
    assert "def create_invoice(order_id," in text
    assert "- files that import orders/service.py: orders/checkout.py" in text
    assert "- tests that will run: tests/test_checkout.py, tests/test_service.py" in (
        text
    )
    assert "previous attempt" not in text


def test_retry_shows_previous_answer_and_error(smelly_copy):
    previous = PreviousAttempt(
        output=refactoring(MAGIC_FIX),
        reason="snippet_not_found",
        error="old_code was not found",
    )
    text = render(smelly_copy, attempt=2, previous=previous)
    assert "## Attempt 2: the previous attempt failed" in text
    assert "- reason: snippet_not_found\n- error:\nold_code was not found" in text
    assert '"new_code": "weight * 2.5 + BASE_SHIPPING"' in text


def test_retry_after_no_output(smelly_copy):
    previous = PreviousAttempt(output=None, reason="no_output", error="No output.")
    text = render(smelly_copy, attempt=3, previous=previous)
    assert "Previous answer:\n(no valid answer)" in text


def test_module_level_occurrence_shows_surrounding_lines(smelly_copy):
    at_module = occurrence("Long statement", "<module>", 4, "A statement ...")
    text = render(smelly_copy, at_module)
    assert "- scope: module level" in text
    assert "# orders/service.py:1-14" in text


def test_system_prompt_has_role_criterion_rules_and_example():
    prompt = system_prompt(MagicNumberAgent.prompt)
    assert prompt.startswith(
        'You are a refactoring agent specialized in the "Magic number" code smell.'
    )
    assert "It ignores 0, 1, 0.0 and 1.0" in prompt
    assert "Replace Magic Number with Symbolic Constant" in prompt
    assert "- Preserve behavior:" in prompt
    assert "- Replace only the reported literal." in prompt
    assert "  12 |     return min(days_late * 0.25, 20)" in prompt
    assert '"new_code": "GRACE_DAYS = 3\\nDAILY_FEE = 0.25\\n"' in prompt

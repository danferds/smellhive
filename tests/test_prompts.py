import pytest
from helpers import MAGIC_10, MAGIC_FIX, occurrence, refactoring

from py_smell_agents.agents.base import AgentRequest, PreviousAttempt
from py_smell_agents.agents.magic_number import MagicNumberAgent
from py_smell_agents.agents.prompts import render_request, system_prompt
from py_smell_agents.analysis.structural_analyzer import analyze_structure
from py_smell_agents.context_tools import CodeContext
from py_smell_agents.contracts import Occurrence
from py_smell_agents.refactor_supervisor import AGENTS


def render(project, occurrence=MAGIC_10, attempt=1, previous=None, earlier=()):
    request = AgentRequest(
        occurrence=occurrence,
        structure=analyze_structure(project, occurrence.file),
        attempt=attempt,
        previous=previous,
        earlier=list(earlier),
    )
    return render_request(request, CodeContext(project))


def test_request_shows_occurrence_and_its_context(smelly_copy):
    text = render(smelly_copy)
    assert "- DPy: Magic number 10 used in shipping_cost." in text
    assert "- scope: shipping_cost\n- line: 32" in text
    assert "  29 | def shipping_cost(weight):" in text
    assert "  32 |     return weight * 2.5 + 10" in text
    assert "   1 | # Projeto de exemplo:" in text
    assert "  10 | CENTS = 2" in text
    assert "def create_invoice(order_id," in text
    assert "- files that import orders/service.py: orders/checkout.py" in text
    assert "- tests that will run: tests/test_checkout.py, tests/test_service.py" in (
        text
    )
    assert "previous attempt" not in text


def test_request_shows_the_start_of_the_module(smelly_copy):
    checkout = smelly_copy / "orders" / "checkout.py"
    source = checkout.read_text(encoding="utf-8") + "\n\nRETRIES = 3\n"
    checkout.write_text(source, encoding="utf-8", newline="\n")
    in_checkout = Occurrence(
        occurrence_id="Long statement:checkout:14",
        smell_type="Long statement",
        file="orders/checkout.py",
        module="checkout",
        class_name="",
        function_name="checkout",
        line_start=14,
        line_end=14,
        details="A statement ...",
    )
    text = render(smelly_copy, in_checkout)
    assert "   1 | from orders.service import (\n   2 |     create_invoice," in text
    assert "   9 | TAX_RATE = 0.1\n" in text
    assert "  10 |" not in text
    assert "| RETRIES = 3" in text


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
    assert "Earlier attempts" not in text


def test_retry_lists_the_earlier_failures(smelly_copy):
    earlier = [
        PreviousAttempt(
            output=None,
            reason="smell_not_removed",
            error="DPy still reports the smell:\nMagic number 10 in shipping_cost.",
        )
    ]
    previous = PreviousAttempt(output=None, reason="no_output", error="No output.")
    text = render(smelly_copy, attempt=3, previous=previous, earlier=earlier)
    assert (
        "Earlier attempts, which also failed:\n- attempt 1, smell_not_removed: "
        "DPy still reports the smell: Magic number 10 in shipping_cost.\n"
    ) in text
    assert text.endswith("without repeating the earlier failures.")


def test_retry_after_no_output(smelly_copy):
    previous = PreviousAttempt(output=None, reason="no_output", error="No output.")
    text = render(smelly_copy, attempt=3, previous=previous)
    assert "Previous answer:\n(no valid answer)" in text


def test_module_level_occurrence_shows_surrounding_lines(smelly_copy):
    at_module = occurrence("Long statement", "<module>", 4, "A statement ...")
    text = render(smelly_copy, at_module)
    assert "- scope: module level" in text
    assert "# orders/service.py:1-14" in text


def test_class_level_occurrence_shows_the_class(smelly_copy):
    in_class = Occurrence(
        occurrence_id="Long identifier:<module>:38",
        smell_type="Long identifier",
        file="orders/models.py",
        module="models",
        class_name="Order",
        function_name="<module>",
        line_start=38,
        line_end=38,
        details="Identifier'...' exceeds the maximum length of 30 characters.",
    )
    text = render(smelly_copy, in_class)
    assert "- scope: class Order" in text
    assert "# orders/models.py:37-49" in text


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


@pytest.mark.parametrize("agent", AGENTS.values(), ids=lambda agent: agent.__name__)
def test_every_agent_prompt_renders_its_example(agent):
    prompt = system_prompt(agent.prompt)
    example = agent.prompt.example.occurrence
    assert f'specialized in the "{example.smell_type}" code smell' in prompt
    assert f"- id: {example.occurrence_id}" in prompt
    assert f"- DPy: {example.details}" in prompt

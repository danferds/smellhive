from itertools import count

import httpx
import openai
import pytest
from helpers import MAGIC_10, SERVICE
from langchain.agents.middleware import model_retry
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolMessage

from py_smell_agents.agents.base import AgentRequest
from py_smell_agents.agents.magic_number import MagicNumberAgent
from py_smell_agents.agents.smell_agent import ProviderError
from py_smell_agents.analysis.structural_analyzer import analyze_structure
from py_smell_agents.contracts import TokenUsage

ANSWER = {
    "plan": "Constante para o frete base.",
    "edits": [
        {
            "file": SERVICE,
            "old_code": "CENTS = 2\n",
            "new_code": "CENTS = 2\nBASE_SHIPPING = 10\n",
        },
        {
            "file": SERVICE,
            "old_code": "weight * 2.5 + 10",
            "new_code": "weight * 2.5 + BASE_SHIPPING",
        },
    ],
    "justification": "Constante nomeada.",
}
CALL_IDS = count()


class FakeModel(GenericFakeChatModel):
    """Modelo com respostas pré-definidas; aceita as ferramentas sem usá-las.
    As primeiras `rejections` chamadas são recusadas pelo "provedor" (400) e as
    `rate_limits` seguintes esbarram no limite de uso (429)."""

    rejections: int = 0
    rate_limits: int = 0
    calls: int = 0
    received: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        self.calls += 1
        self.received = messages
        if self.calls <= self.rejections:
            raise status_error(
                openai.BadRequestError,
                400,
                "Tool choice is required, but model did not call a tool",
            )
        if self.calls <= self.rejections + self.rate_limits:
            raise status_error(openai.RateLimitError, 429, "Provider returned error")
        return super()._generate(messages, *args, **kwargs)


def status_error(error, status, message):
    request = httpx.Request("POST", "https://llm.test/chat/completions")
    return error(message, response=httpx.Response(status, request=request), body=None)


@pytest.fixture
def waits(monkeypatch):
    """As pausas entre as repetições, registradas sem esperar de verdade."""
    waited = []
    monkeypatch.setattr(model_retry.time, "sleep", waited.append)
    return waited


def ai(*calls, text="", finish_reason=None):
    return AIMessage(
        content=text,
        tool_calls=[
            {"name": name, "args": args, "id": f"call_{next(CALL_IDS)}"}
            for name, args in calls
        ],
        usage_metadata={"input_tokens": 100, "output_tokens": 20, "total_tokens": 120},
        response_metadata={"finish_reason": finish_reason} if finish_reason else {},
    )


def refactor(
    project, *messages, rejections=0, rate_limits=0, max_model_calls=10, model=None
):
    model = model or FakeModel(
        messages=iter(messages), rejections=rejections, rate_limits=rate_limits
    )
    agent = MagicNumberAgent(model, project, max_model_calls)
    request = AgentRequest(
        occurrence=MAGIC_10,
        structure=analyze_structure(project, SERVICE),
        attempt=1,
    )
    return agent.refactor(request)


def test_repeated_tool_call_gets_a_warning_instead_of_the_result(smelly_copy):
    read = ("read_function", {"file": SERVICE, "name": "shipping_cost"})
    answer = ai(("RefactoringOutput", ANSWER))
    model = FakeModel(messages=iter([ai(read), ai(read), answer]))
    response = refactor(smelly_copy, model=model)
    first, repeated = [m for m in model.received if isinstance(m, ToolMessage)]
    assert "def shipping_cost(weight):" in first.text
    assert repeated.text.startswith("You already called read_function")
    assert response.output.model_dump() == ANSWER
    assert len(response.tool_calls) == 2


def test_same_call_twice_in_one_message_runs_both(smelly_copy):
    read = ("read_function", {"file": SERVICE, "name": "shipping_cost"})
    answer = ai(("RefactoringOutput", ANSWER))
    model = FakeModel(messages=iter([ai(read, read), answer]))
    refactor(smelly_copy, model=model)
    results = [m.text for m in model.received if isinstance(m, ToolMessage)]
    assert all("def shipping_cost(weight):" in r for r in results)
    assert len(results) == 2


def test_reads_context_then_answers(smelly_copy):
    response = refactor(
        smelly_copy,
        ai(("read_function", {"file": SERVICE, "name": "shipping_cost"})),
        ai(("RefactoringOutput", ANSWER)),
    )
    assert response.output.model_dump() == ANSWER
    assert response.error is None
    assert response.tokens == TokenUsage(input=200, output=40)  # as duas chamadas
    assert response.tool_calls == [
        "read_function(file='orders/service.py', name='shipping_cost')"
    ]


def test_text_answer_is_no_output(smelly_copy):
    response = refactor(smelly_copy, ai(text="I would add a constant."))
    assert response.output is None
    assert response.error == (
        "No valid RefactoringOutput was returned.\n"
        "Last message: I would add a constant."
    )
    assert response.tokens == TokenUsage(input=100, output=20)


def test_invalid_output_until_the_call_limit(smelly_copy):
    invalid = ai(("RefactoringOutput", ANSWER | {"edits": []}))
    response = refactor(smelly_copy, invalid, invalid, max_model_calls=2)
    assert response.output is None
    assert "Last message: Model call limits exceeded" in response.error
    assert "Last RefactoringOutput error:" in response.error
    assert response.tokens == TokenUsage(input=200, output=40)


def test_provider_rejection_is_retried_in_the_same_attempt(smelly_copy):
    response = refactor(smelly_copy, ai(("RefactoringOutput", ANSWER)), rejections=2)
    assert response.output.model_dump() == ANSWER
    assert response.tokens == TokenUsage(input=100, output=20)


def test_provider_rejection_after_the_retries_is_no_output(smelly_copy):
    response = refactor(smelly_copy, rejections=3)  # a chamada e as 2 repetições
    assert response.output is None
    assert response.error.startswith("The provider rejected the model's response:")
    assert "did not call a tool" in response.error


def test_rate_limit_waits_and_repeats_the_same_call(smelly_copy, waits):
    response = refactor(
        smelly_copy, ai(("RefactoringOutput", ANSWER)), rate_limits=3, max_model_calls=1
    )
    assert response.output.model_dump() == ANSWER
    assert waits == pytest.approx([30, 60, 120], rel=0.25)


def test_rate_limit_that_persists_interrupts_the_run(smelly_copy, waits):
    with pytest.raises(openai.RateLimitError):
        refactor(smelly_copy, rate_limits=9)
    assert waits == pytest.approx([30, 60, 120, 240, 300, 300, 300, 300], rel=0.25)


def test_provider_error_midway_is_retried_in_the_same_attempt(smelly_copy):
    # o OpenRouter devolve finish_reason "error" quando o provedor cai no meio
    response = refactor(
        smelly_copy, ai(finish_reason="error"), ai(("RefactoringOutput", ANSWER))
    )
    assert response.output.model_dump() == ANSWER
    assert response.tokens == TokenUsage(input=200, output=40)


def test_provider_error_that_persists_interrupts_the_attempt(smelly_copy):
    errors = [ai(finish_reason="error") for _ in range(3)]
    with pytest.raises(ProviderError):
        refactor(smelly_copy, *errors)


def test_empty_answer_shows_why_the_model_stopped(smelly_copy):
    response = refactor(smelly_copy, ai(finish_reason="length"))
    assert response.error == (
        "No valid RefactoringOutput was returned.\n"
        "Last message: (empty) (finish_reason: length)"
    )

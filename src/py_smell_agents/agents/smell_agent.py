"""Base dos agentes especializados: create_agent com as CodeContextTools e o
RefactoringOutput como ferramenta de saída. Cada subclasse define o prompt do
seu smell."""

from collections.abc import Callable
from pathlib import Path

import openai
from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ModelRequest,
    ModelResponse,
    ModelRetryMiddleware,
    ToolCallRequest,
    wrap_model_call,
    wrap_tool_call,
)
from langchain.agents.structured_output import ToolStrategy
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    HumanMessage,
    ToolCall,
    ToolMessage,
)
from langchain_core.outputs import LLMResult

from py_smell_agents.agents.base import AgentRequest, AgentResponse
from py_smell_agents.agents.prompts import SmellPrompt, render_request, system_prompt
from py_smell_agents.context_tools import CodeContext
from py_smell_agents.contracts import RefactoringOutput, TokenUsage

MAX_MODEL_CALLS = 20  # por tentativa: leituras de contexto + resposta final
PROVIDER_RETRIES = 2
RATE_LIMIT_RETRIES = 8
RATE_LIMIT_WAIT_S = 30
RATE_LIMIT_MAX_WAIT_S = 300
OUTPUT_TOOL = RefactoringOutput.__name__
MAX_ERROR_CHARS = 500


class ProviderError(Exception):
    """O provedor interrompeu a geração no meio (finish_reason "error", como o
    OpenRouter informa). É falha de infraestrutura, não do modelo."""


class _RateLimitRetry(ModelRetryMiddleware):
    """Espera o limite de uso do provedor (429) passar e repete a mesma chamada,
    em vez de interromper a execução. As repetições não contam no limite de
    chamadas da tentativa."""

    def __init__(self):
        super().__init__(
            max_retries=RATE_LIMIT_RETRIES,
            retry_on=(openai.RateLimitError,),
            on_failure="error",
            initial_delay=RATE_LIMIT_WAIT_S,
            max_delay=RATE_LIMIT_MAX_WAIT_S,
        )


@wrap_model_call
def _provider_error(
    request: ModelRequest, handler: Callable[[ModelRequest], ModelResponse]
) -> ModelResponse:
    """Transforma o erro do provedor no meio da geração em exceção, para o
    ModelRetryMiddleware repetir a chamada."""
    response = handler(request)
    for message in response.result:
        if isinstance(message, AIMessage) and _finish_reason(message) == "error":
            raise ProviderError("The provider stopped the generation midway.")
    return response


@wrap_tool_call
def _repeated_call(
    request: ToolCallRequest, handler: Callable[[ToolCallRequest], ToolMessage]
) -> ToolMessage:
    """Não executa de novo uma chamada idêntica a uma anterior da tentativa: o
    modelo recebe um aviso no lugar do mesmo resultado, para sair do laço."""
    call = request.tool_call
    if not _called_before(request.state["messages"], call):
        return handler(request)
    return ToolMessage(
        f"You already called {call['name']} with these same arguments in this "
        "attempt; its result is above. Do not repeat the call: use that result, "
        f"call another tool or return {OUTPUT_TOOL}.",
        tool_call_id=call["id"],
        name=call["name"],
        status="error",
    )


def _called_before(messages: list[AnyMessage], call: ToolCall) -> bool:
    for message in messages:
        if not isinstance(message, AIMessage):
            continue
        if any(c["id"] == call["id"] for c in message.tool_calls):
            continue
        if any(
            c["name"] == call["name"] and c["args"] == call["args"]
            for c in message.tool_calls
        ):
            return True
    return False


class SmellAgent:
    prompt: SmellPrompt

    def __init__(
        self,
        llm: BaseChatModel,
        repo_root: str | Path,
        max_model_calls: int = MAX_MODEL_CALLS,
    ):
        self.context = CodeContext(repo_root)
        self.system_prompt = system_prompt(self.prompt)
        self.agent = create_agent(
            llm,
            self.context.tools(),
            system_prompt=self.system_prompt,
            response_format=ToolStrategy(RefactoringOutput),
            middleware=[
                ModelCallLimitMiddleware(run_limit=max_model_calls),
                ModelRetryMiddleware(
                    max_retries=PROVIDER_RETRIES,
                    retry_on=(openai.BadRequestError, ProviderError),
                    on_failure="error",
                ),
                _RateLimitRetry(),
                _provider_error,
                _repeated_call,
            ],
        )

    def refactor(self, request: AgentRequest) -> AgentResponse:
        tokens = _TokenCounter()
        message = HumanMessage(render_request(request, self.context))
        try:
            result = self.agent.invoke(
                {"messages": [message]}, config={"callbacks": [tokens]}
            )
        except openai.BadRequestError as e:
            return AgentResponse(
                error=f"The provider rejected the model's response: {_short(str(e))}",
                tokens=tokens.usage,
            )
        output = result.get("structured_response")
        messages = result["messages"]
        return AgentResponse(
            output=output,
            error=None if output else _no_output_error(messages),
            tokens=tokens.usage,
            tool_calls=_tool_calls(messages),
        )


class _TokenCounter(BaseCallbackHandler):
    """Soma os tokens de todas as chamadas ao modelo, mesmo se uma delas falhar."""

    def __init__(self):
        self.usage = TokenUsage()

    def on_llm_end(self, response: LLMResult, **kwargs) -> None:
        for generations in response.generations:
            for generation in generations:
                message = getattr(generation, "message", None)
                usage = getattr(message, "usage_metadata", None)
                if usage:
                    self.usage += TokenUsage(
                        input=usage["input_tokens"], output=usage["output_tokens"]
                    )


def _tool_calls(messages: list[AnyMessage]) -> list[str]:
    return [
        f"{call['name']}({', '.join(f'{k}={v!r}' for k, v in call['args'].items())})"
        for m in messages
        if isinstance(m, AIMessage)
        for call in m.tool_calls
        if call["name"] != OUTPUT_TOOL
    ]


def _no_output_error(messages: list[AnyMessage]) -> str:
    """Explica ao agente, na próxima tentativa, por que não houve resposta."""
    notes = [f"No valid {OUTPUT_TOOL} was returned."]
    last = next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)
    if last:
        text = _short(last.text) if last.text else "(empty)"
        reason = _finish_reason(last)
        stop = f" (finish_reason: {reason})" if reason else ""
        notes.append(f"Last message: {text}{stop}")
    rejected = [
        m for m in messages if isinstance(m, ToolMessage) and m.name == OUTPUT_TOOL
    ]
    if rejected:
        notes.append(f"Last {OUTPUT_TOOL} error: {_short(rejected[-1].text)}")
    return "\n".join(notes)


def _finish_reason(message: AIMessage) -> str | None:
    """Por que o modelo parou: stop, tool_calls, length (teto de tokens), error..."""
    return message.response_metadata.get("finish_reason")


def _short(text: str) -> str:
    text = text.strip()
    return text if len(text) <= MAX_ERROR_CHARS else text[:MAX_ERROR_CHARS] + "..."

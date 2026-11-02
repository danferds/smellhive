"""Base dos agentes especializados: create_agent com as CodeContextTools e o
RefactoringOutput como ferramenta de saída. Cada subclasse define o prompt do
seu smell."""

from pathlib import Path

import openai
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ModelRetryMiddleware
from langchain.agents.structured_output import ToolStrategy
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from langchain_core.outputs import LLMResult

from py_smell_agents.agents.base import AgentRequest, AgentResponse
from py_smell_agents.agents.prompts import SmellPrompt, render_request, system_prompt
from py_smell_agents.context_tools import CodeContext
from py_smell_agents.contracts import RefactoringOutput, TokenUsage

MAX_MODEL_CALLS = 10  # por tentativa: leituras de contexto + resposta final
PROVIDER_RETRIES = 2
OUTPUT_TOOL = RefactoringOutput.__name__
MAX_ERROR_CHARS = 500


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
                    retry_on=(openai.BadRequestError,),
                    on_failure="error",
                ),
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
    if last and last.text:
        notes.append(f"Last message: {_short(last.text)}")
    rejected = [
        m for m in messages if isinstance(m, ToolMessage) and m.name == OUTPUT_TOOL
    ]
    if rejected:
        notes.append(f"Last {OUTPUT_TOOL} error: {_short(rejected[-1].text)}")
    return "\n".join(notes)


def _short(text: str) -> str:
    text = text.strip()
    return text if len(text) <= MAX_ERROR_CHARS else text[:MAX_ERROR_CHARS] + "..."

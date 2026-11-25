"""LLM configuration read from environment variables (.env)."""

import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

MAX_RETRIES = 6
MAX_TOKENS = 32_000


def provider_preference(provider: str | None) -> dict | None:
    """Provider preference on OpenRouter (LLM_PROVIDER)"""
    return {"only": [provider], "allow_fallbacks": False} if provider else None


def max_output_tokens() -> int:
    """Token limit of each model response, reasoning included (LLM_MAX_TOKENS).
    OpenCode gets the same value."""
    return int(os.getenv("LLM_MAX_TOKENS") or MAX_TOKENS)


def get_llm(temperature: float = 0.0) -> ChatOpenAI:
    model = os.getenv("LLM_MODEL")
    api_key = os.getenv("LLM_API_KEY")
    if not model or not api_key:
        raise RuntimeError(
            "Set LLM_MODEL and LLM_API_KEY in the .env file (see .env.example)."
        )
    preference = provider_preference(os.getenv("LLM_PROVIDER"))
    return ChatOpenAI(
        model=model,
        api_key=api_key,
        base_url=os.getenv("LLM_BASE_URL") or None,
        temperature=temperature,
        reasoning_effort=os.getenv("LLM_REASONING_EFFORT") or None,
        max_tokens=max_output_tokens(),
        max_retries=MAX_RETRIES,
        extra_body={"provider": preference} if preference else None,
    )

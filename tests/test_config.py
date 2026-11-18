from py_smell_agents.config import MAX_TOKENS, get_llm, max_output_tokens


def test_response_size_is_limited(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "modelo")
    monkeypatch.setenv("LLM_API_KEY", "chave")
    monkeypatch.delenv("LLM_MAX_TOKENS", raising=False)
    assert get_llm().max_tokens == max_output_tokens() == MAX_TOKENS
    monkeypatch.setenv("LLM_MAX_TOKENS", "393216")
    assert get_llm().max_tokens == max_output_tokens() == 393216


def test_provider_is_pinned_only_when_set(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "modelo")
    monkeypatch.setenv("LLM_API_KEY", "chave")
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert get_llm().extra_body is None
    monkeypatch.setenv("LLM_PROVIDER", "mistral")
    assert get_llm().extra_body == {
        "provider": {"only": ["mistral"], "allow_fallbacks": False}
    }

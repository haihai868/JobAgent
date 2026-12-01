"""
Tests verifying the multi-provider LLM abstraction layer with Groq and Mistral AI additions.
"""

import os
from unittest.mock import patch
from app.integrations.llm.llm import get_llm_model, is_llm_configured


def test_groq_provider_initialization():
    """Verify get_llm_model initializes Groq provider with llama-3.1-8b-instant default."""
    model = get_llm_model(provider="groq", api_key="gsk_test123")
    assert model is not None
    assert getattr(model, "model_name", None) == "llama-3.1-8b-instant" or getattr(model, "model", None) == "llama-3.1-8b-instant"


def test_groq_custom_model_and_params():
    """Verify get_llm_model respects custom model name, temperature, and timeout for Groq."""
    model = get_llm_model(
        provider="groq",
        model_name="llama-3.3-70b-versatile",
        api_key="gsk_test123",
        temperature=0.5,
        timeout=45,
    )
    assert model is not None
    assert getattr(model, "model_name", None) == "llama-3.3-70b-versatile" or getattr(model, "model", None) == "llama-3.3-70b-versatile"
    assert model.temperature == 0.5


def test_mistral_provider_initialization():
    """Verify get_llm_model initializes Mistral AI provider with mistral-small-latest default."""
    model = get_llm_model(provider="mistral", api_key="mistral_test123")
    assert model is not None
    assert getattr(model, "model_name", None) == "mistral-small-latest" or getattr(model, "model", None) == "mistral-small-latest"


def test_mistral_custom_model_and_params():
    """Verify get_llm_model respects custom model name for Mistral AI."""
    model = get_llm_model(
        provider="mistralai",
        model_name="mistral-large-latest",
        api_key="mistral_test123",
        temperature=0.2,
    )
    assert model is not None
    assert getattr(model, "model_name", None) == "mistral-large-latest" or getattr(model, "model", None) == "mistral-large-latest"
    assert model.temperature == 0.2


def test_is_llm_configured_groq_and_mistral():
    """Verify is_llm_configured returns True when appropriate API keys are set."""
    with patch.dict(os.environ, {"TESTING": "0", "LLM_PROVIDER": "groq", "GROQ_API_KEY": "gsk_test"}):
        assert is_llm_configured() is True

    with patch.dict(os.environ, {"TESTING": "0", "LLM_PROVIDER": "groq", "GROQ_API_KEY": ""}):
        assert is_llm_configured() is False

    with patch.dict(os.environ, {"TESTING": "0", "LLM_PROVIDER": "mistral", "MISTRAL_API_KEY": "mis_test"}):
        assert is_llm_configured() is True

    with patch.dict(os.environ, {"TESTING": "0", "LLM_PROVIDER": "mistral", "MISTRAL_API_KEY": ""}):
        assert is_llm_configured() is False


def test_9router_provider_initialization_defaults():
    """Verify 9router initializes locally via ChatOpenAI with gemini/gemini-3.5-flash-lite default."""
    with patch.dict(
        os.environ,
        {"LLM_PROVIDER": "gemini", "LLM_MODEL": "gemini-3.5-flash-lite", "NINEROUTER_MODEL": "", "NINEROUTER_API_KEY": ""},
    ):
        model = get_llm_model(provider="9router")
        assert model is not None
        assert getattr(model, "model_name", None) == "gemini/gemini-3.5-flash-lite"
        assert getattr(model, "openai_api_base", None) == "http://localhost:20128/v1"
        assert getattr(model, "max_retries", None) == 1


def test_gemini_default_model_and_timeout_retries():
    """Verify gemini defaults to gemini-3.5-flash-lite with timeout=25 and max_retries=1."""
    with patch.dict(
        os.environ,
        {"LLM_PROVIDER": "gemini", "LLM_MODEL": "", "GEMINI_API_KEY": "gemini_test123"},
    ):
        model = get_llm_model(provider="gemini")
        assert model is not None
        assert getattr(model, "model", None) == "gemini-3.5-flash-lite"
        assert getattr(model, "timeout", None) == 25
        assert getattr(model, "max_retries", None) == 1


def test_9router_custom_model_base_url_and_key():
    """Verify 9router respects NINEROUTER_MODEL, NINEROUTER_BASE_URL, and explicit overrides."""
    with patch.dict(
        os.environ,
        {
            "NINEROUTER_BASE_URL": "http://127.0.0.1:20128/v1",
            "NINEROUTER_MODEL": "code-agent",
            "NINEROUTER_API_KEY": "nr_secret",
        },
    ):
        model = get_llm_model(provider="ninerouter", temperature=0.3)
        assert model is not None
        assert getattr(model, "model_name", None) == "code-agent"
        assert getattr(model, "openai_api_base", None) == "http://127.0.0.1:20128/v1"
        assert model.temperature == 0.3

        explicit_model = get_llm_model(
            provider="9router",
            model_name="if/kimi-k2-thinking",
            base_url="http://localhost:29999/v1",
            api_key="custom_key",
        )
        assert getattr(explicit_model, "model_name", None) == "if/kimi-k2-thinking"
        assert getattr(explicit_model, "openai_api_base", None) == "http://localhost:29999/v1"


def test_global_llm_model_does_not_leak_across_providers():
    """Verify global LLM_MODEL only applies to the active provider, not cross-provider calls."""
    with patch.dict(
        os.environ,
        {"LLM_PROVIDER": "gemini", "LLM_MODEL": "gemini-2.5-flash", "GEMINI_API_KEY": "gemini_test123"},
    ):
        groq_model = get_llm_model(provider="groq", api_key="gsk_test123")
        assert getattr(groq_model, "model_name", None) == "llama-3.1-8b-instant"

        gemini_model = get_llm_model()
        assert getattr(gemini_model, "model", None) == "gemini-2.5-flash"

    with patch.dict(os.environ, {"LLM_PROVIDER": "9router", "LLM_MODEL": "if/kimi-k2-thinking", "NINEROUTER_MODEL": ""}):
        router_model = get_llm_model()
        assert getattr(router_model, "model_name", None) == "if/kimi-k2-thinking"


def test_is_llm_configured_9router():
    """Verify is_llm_configured treats local 9router base URL as configured unless disabled."""
    with patch.dict(os.environ, {"TESTING": "0", "LLM_PROVIDER": "9router", "NINEROUTER_API_KEY": ""}):
        assert is_llm_configured() is True

    with patch.dict(
        os.environ,
        {"TESTING": "0", "LLM_PROVIDER": "9router", "NINEROUTER_BASE_URL": "", "NINEROUTER_API_KEY": ""},
    ):
        assert is_llm_configured() is False

    with patch.dict(
        os.environ,
        {"TESTING": "0", "LLM_PROVIDER": "9router", "NINEROUTER_BASE_URL": "", "NINEROUTER_API_KEY": "nr_key"},
    ):
        assert is_llm_configured() is True


def test_9router_structured_output_defaults_to_function_calling():
    """Verify 9router uses method='function_calling' by default so proxies do not ignore json_schema."""
    from langchain_openai import ChatOpenAI
    from pydantic import BaseModel

    class _DummyRoute(BaseModel):
        next: str
        is_multi_intent: bool = False

    router_llm = get_llm_model(provider="9router", model_name="gemini/gemini-3.5-flash-lite")
    assert isinstance(router_llm, ChatOpenAI)

    with patch.object(ChatOpenAI, "with_structured_output", return_value="mocked_runnable") as spy:
        res = router_llm.with_structured_output(_DummyRoute)
        assert res == "mocked_runnable"
        spy.assert_called_once()
        _, kwargs = spy.call_args
        assert kwargs["method"] == "function_calling"

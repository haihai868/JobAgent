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

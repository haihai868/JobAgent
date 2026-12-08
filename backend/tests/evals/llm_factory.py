"""
Subject LLM, independent Eval Judge LLM, and Embeddings factories for JobAgent Evals (IMP-33A).

Separates Subject chatbot execution from Eval Judge & Embeddings configuration
to avoid self-preference bias and support flexible providers (9Router, Gemini, OpenRouter, OpenAI).
"""

import os
from dataclasses import dataclass
from typing import Any, Optional, Tuple

from app.core.config import settings
from app.integrations.llm.llm import _canonical_provider, get_llm_model


@dataclass(frozen=True)
class EvalModelSelection:
    subject_provider: str
    subject_model: Optional[str]
    judge_provider: str
    judge_model: str
    judge_temperature: float
    embedding_provider: str
    embedding_model: str


def _env_or_none(key: str) -> Optional[str]:
    val = os.getenv(key)
    if val is not None and val.strip():
        return val.strip()
    return None


def resolve_eval_models_config() -> EvalModelSelection:
    """Resolve active Subject, Judge, and Embedding settings from environment variables."""
    subj_prov = _canonical_provider(
        _env_or_none("EVAL_SUBJECT_PROVIDER")
        or _env_or_none("LLM_PROVIDER")
        or settings.LLM_PROVIDER
        or "9router"
    )
    subj_model = _env_or_none("EVAL_SUBJECT_MODEL") or _env_or_none("LLM_MODEL") or (settings.LLM_MODEL or None)

    explicit_judge_prov = _env_or_none("EVAL_JUDGE_PROVIDER")
    if explicit_judge_prov:
        judge_prov = _canonical_provider(explicit_judge_prov)
    elif subj_prov == "9router":
        # Prefer cross-provider gateway if OpenRouter key exists; otherwise use 9Router with a distinct judge model
        judge_prov = "openrouter" if (_env_or_none("OPENROUTER_API_KEY") or settings.OPENROUTER_API_KEY) else "9router"
    elif _env_or_none("NINEROUTER_BASE_URL") or settings.NINEROUTER_BASE_URL:
        judge_prov = "9router"
    else:
        judge_prov = subj_prov

    explicit_judge_model = _env_or_none("EVAL_JUDGE_MODEL")
    if explicit_judge_model:
        judge_model = explicit_judge_model
    elif judge_prov == "openrouter":
        judge_model = "openai/gpt-4o-mini"
    elif judge_prov == "9router":
        judge_model = "oc/deepseek-v4.1-flash-free" if "gemini" in (subj_model or "").lower() else "gemini/gemini-3.5-flash-lite"
    elif judge_prov == "openai":
        judge_model = "gpt-4o-mini"
    elif judge_prov == "anthropic":
        judge_model = "claude-3-5-haiku-20241022"
    else:
        judge_model = "gemini-3.5-flash-lite"

    judge_temp_str = _env_or_none("EVAL_JUDGE_TEMPERATURE")
    judge_temp = float(judge_temp_str) if judge_temp_str is not None else 0.0

    explicit_emb_prov = _env_or_none("EVAL_EMBEDDING_PROVIDER")
    if explicit_emb_prov:
        emb_prov = _canonical_provider(explicit_emb_prov)
    elif _env_or_none("GEMINI_API_KEY") or _env_or_none("GOOGLE_API_KEY") or settings.GEMINI_API_KEY:
        emb_prov = "gemini"
    elif _env_or_none("OPENAI_API_KEY") or settings.OPENAI_API_KEY:
        emb_prov = "openai"
    else:
        emb_prov = "9router"

    explicit_emb_model = _env_or_none("EVAL_EMBEDDING_MODEL")
    if explicit_emb_model:
        emb_model = explicit_emb_model
    elif emb_prov == "gemini":
        emb_model = "models/gemini-embedding-001"
    else:
        emb_model = "text-embedding-3-small"

    return EvalModelSelection(
        subject_provider=subj_prov,
        subject_model=subj_model,
        judge_provider=judge_prov,
        judge_model=judge_model,
        judge_temperature=judge_temp,
        embedding_provider=emb_prov,
        embedding_model=emb_model,
    )


def get_subject_llm(
    provider: Optional[str] = None,
    model_name: Optional[str] = None,
    temperature: Optional[float] = None,
) -> Any:
    """Create the Subject LLM matching production configuration (or explicit override)."""
    cfg = resolve_eval_models_config()
    return get_llm_model(
        provider=provider or cfg.subject_provider,
        model_name=model_name or cfg.subject_model,
        temperature=temperature,
    )


def get_judge_llm(
    provider: Optional[str] = None,
    model_name: Optional[str] = None,
    temperature: Optional[float] = None,
) -> Any:
    """Create the deterministic (temperature=0.0) Eval Judge LLM."""
    cfg = resolve_eval_models_config()
    return get_llm_model(
        provider=provider or cfg.judge_provider,
        model_name=model_name or cfg.judge_model,
        temperature=cfg.judge_temperature if temperature is None else temperature,
    )


def get_eval_embeddings(
    provider: Optional[str] = None,
    model_name: Optional[str] = None,
) -> Any:
    """
    Create an Embeddings client for Ragas AnswerRelevancy / semantic checks.
    Supports 'gemini', 'openai', and OpenAI-compatible '9router' endpoints.
    """
    cfg = resolve_eval_models_config()
    prov = _canonical_provider(provider or cfg.embedding_provider)
    emb_model = model_name or cfg.embedding_model

    if prov == "gemini":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        api_key = (
            _env_or_none("GEMINI_API_KEY")
            or _env_or_none("GOOGLE_API_KEY")
            or settings.GEMINI_API_KEY
        )
        return GoogleGenerativeAIEmbeddings(
            model=emb_model,
            google_api_key=api_key,
        )

    if prov in {"openai", "9router"}:
        from langchain_openai import OpenAIEmbeddings

        if prov == "9router":
            api_key = _env_or_none("NINEROUTER_API_KEY") or settings.NINEROUTER_API_KEY or "9router-local"
            base_url = _env_or_none("NINEROUTER_BASE_URL") or settings.NINEROUTER_BASE_URL or "http://localhost:20128/v1"
        else:
            api_key = _env_or_none("OPENAI_API_KEY") or settings.OPENAI_API_KEY
            base_url = _env_or_none("OPENAI_BASE_URL") or settings.OPENAI_BASE_URL or None

        return OpenAIEmbeddings(
            model=emb_model,
            api_key=api_key,
            base_url=base_url,
        )

    raise ValueError(f"Unsupported embedding provider '{prov}'. Use 'gemini', 'openai', or '9router'.")


def get_ragas_judge_and_embeddings(
    judge_provider: Optional[str] = None,
    judge_model: Optional[str] = None,
    embedding_provider: Optional[str] = None,
    embedding_model: Optional[str] = None,
) -> Tuple[Any, Any]:
    """Return Ragas-wrapped (judge_llm, embeddings) ready for ragas.evaluate(...)."""
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper

    judge_llm = get_judge_llm(provider=judge_provider, model_name=judge_model)
    embeddings = get_eval_embeddings(provider=embedding_provider, model_name=embedding_model)
    return LangchainLLMWrapper(judge_llm), LangchainEmbeddingsWrapper(embeddings)


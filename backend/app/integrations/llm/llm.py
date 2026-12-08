import os
from pathlib import Path
from typing import Optional, Any
from dotenv import load_dotenv

from app.core.config import settings

# Load .env relative to backend root
env_path = Path(__file__).resolve().parent.parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(dotenv_path=env_path)
else:
    load_dotenv()


_PROVIDER_ALIASES = {
    "google": "gemini",
    "open_router": "openrouter",
    "claude": "anthropic",
    "mistralai": "mistral",
    "ninerouter": "9router",
    "9router": "9router",
}


def _canonical_provider(name: str) -> str:
    cleaned = (name or "").lower().strip()
    return _PROVIDER_ALIASES.get(cleaned, cleaned)


def _resolve_model_name(
    canonical_provider: str,
    explicit_model: Optional[str],
    provider_arg: Optional[str],
    default_model: str,
    provider_specific_env_key: Optional[str] = None,
    provider_specific_setting: str = "",
) -> str:
    """Resolve model name without leaking global LLM_MODEL across explicit provider overrides."""
    if explicit_model and explicit_model.strip():
        return explicit_model.strip()

    if provider_specific_env_key:
        if provider_specific_env_key in os.environ:
            spec_model = os.environ[provider_specific_env_key].strip()
        else:
            spec_model = (provider_specific_setting or "").strip()
        if spec_model:
            return spec_model

    active_env_provider = _canonical_provider(
        os.getenv("LLM_PROVIDER") or settings.LLM_PROVIDER or "gemini"
    )
    if provider_arg is None or canonical_provider == active_env_provider:
        if "LLM_MODEL" in os.environ:
            global_model = os.environ["LLM_MODEL"].strip()
        else:
            global_model = (settings.LLM_MODEL or "").strip()
        if global_model:
            return global_model

    return default_model


_NINEROUTER_CHAT_CLS: Optional[type] = None


def _get_ninerouter_chat_cls() -> type:
    """Lazily build ChatOpenAI subclass for 9Router defaulting structured output to function_calling."""
    global _NINEROUTER_CHAT_CLS
    if _NINEROUTER_CHAT_CLS is None:
        from langchain_openai import ChatOpenAI

        class _NineRouterChatOpenAI(ChatOpenAI):
            """ChatOpenAI subclass using function_calling for structured outputs on 9Router gateways."""

            def with_structured_output(
                self,
                schema: Any = None,
                *,
                method: str = "function_calling",
                include_raw: bool = False,
                strict: Optional[bool] = None,
                tools: Optional[list] = None,
                **kwargs: Any,
            ) -> Any:
                return super().with_structured_output(
                    schema,
                    method=method,
                    include_raw=include_raw,
                    strict=strict,
                    tools=tools,
                    **kwargs,
                )

        _NINEROUTER_CHAT_CLS = _NineRouterChatOpenAI
    return _NINEROUTER_CHAT_CLS


def get_llm_model(
    provider: Optional[str] = None,
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    temperature: Optional[float] = None,
    timeout: Optional[int] = None,
    max_retries: Optional[int] = None,
) -> Any:
    """
    Factory function returning a configured LangChain ChatModel based on provider.
    Supported providers:
      - 'gemini': Google Generative AI (ChatGoogleGenerativeAI)
      - 'openai': OpenAI Official API (ChatOpenAI)
      - 'openrouter': OpenRouter unified API (ChatOpenAI with OpenRouter baseURL)
      - 'anthropic': Anthropic Claude (ChatAnthropic)
      - 'groq': Groq high-speed inference (ChatGroq / ChatOpenAI fallback)
      - 'mistral': Mistral AI (ChatMistralAI / ChatOpenAI fallback)
      - '9router': 9Router local OpenAI-compatible gateway (ChatOpenAI)
      - 'mock': None (for headless unit testing without API keys)
    """
    prov = _canonical_provider(provider or os.getenv("LLM_PROVIDER") or settings.LLM_PROVIDER or "gemini")
    temp = temperature if temperature is not None else float(os.getenv("LLM_TEMPERATURE", settings.LLM_TEMPERATURE))
    tout = timeout if timeout is not None else int(os.getenv("LLM_TIMEOUT", settings.LLM_TIMEOUT))
    retries = max_retries if max_retries is not None else int(os.getenv("LLM_MAX_RETRIES", settings.LLM_MAX_RETRIES))

    # 1. Gemini
    if prov == "gemini":
        gemini_key = (
            api_key
            or os.getenv("GEMINI_API_KEY")
            or settings.GEMINI_API_KEY
            or os.getenv("GOOGLE_API_KEY")
        )
        if gemini_key and not os.getenv("GOOGLE_API_KEY"):
            os.environ["GOOGLE_API_KEY"] = gemini_key

        name = _resolve_model_name(prov, model_name, provider, "gemini-3.5-flash-lite")
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=name,
            temperature=temp,
            google_api_key=gemini_key or None,
            max_retries=retries,
            timeout=tout,
        )

    # 2. OpenAI
    elif prov == "openai":
        openai_key = api_key or os.getenv("OPENAI_API_KEY") or settings.OPENAI_API_KEY
        b_url = base_url or os.getenv("OPENAI_BASE_URL") or settings.OPENAI_BASE_URL or None
        name = _resolve_model_name(prov, model_name, provider, "gpt-4o-mini")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=name,
            temperature=temp,
            api_key=openai_key or None,
            base_url=b_url,
            max_retries=retries,
            timeout=tout,
        )

    # 3. OpenRouter
    elif prov == "openrouter":
        openrouter_key = (
            api_key
            or os.getenv("OPENROUTER_API_KEY")
            or settings.OPENROUTER_API_KEY
            or os.getenv("OPENAI_API_KEY")
        )
        b_url = (
            base_url
            or os.getenv("OPENROUTER_BASE_URL")
            or settings.OPENROUTER_BASE_URL
            or "https://openrouter.ai/api/v1"
        )
        name = _resolve_model_name(prov, model_name, provider, "google/gemini-2.5-flash")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=name,
            temperature=temp,
            api_key=openrouter_key or None,
            base_url=b_url,
            max_retries=retries,
            timeout=tout,
        )

    # 4. Anthropic
    elif prov == "anthropic":
        anthropic_key = api_key or os.getenv("ANTHROPIC_API_KEY") or settings.ANTHROPIC_API_KEY
        name = _resolve_model_name(prov, model_name, provider, "claude-3-5-haiku-20241022")
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=name,
            temperature=temp,
            api_key=anthropic_key or None,
            max_retries=retries,
            timeout=tout,
        )

    # 5. Groq (High-speed inference)
    elif prov == "groq":
        groq_key = api_key or os.getenv("GROQ_API_KEY") or settings.GROQ_API_KEY
        name = _resolve_model_name(prov, model_name, provider, "llama-3.1-8b-instant")
        try:
            from langchain_groq import ChatGroq
            return ChatGroq(
                model=name,
                temperature=temp,
                api_key=groq_key or None,
                max_retries=retries,
                timeout=tout,
            )
        except ImportError:
            from langchain_openai import ChatOpenAI
            b_url = base_url or os.getenv("GROQ_BASE_URL") or settings.GROQ_BASE_URL or "https://api.groq.com/openai/v1"
            return ChatOpenAI(
                model=name,
                temperature=temp,
                api_key=groq_key or None,
                base_url=b_url,
                max_retries=retries,
                timeout=tout,
            )

    # 6. Mistral AI
    elif prov == "mistral":
        mistral_key = (
            api_key
            or os.getenv("MISTRAL_API_KEY")
            or settings.MISTRAL_API_KEY
            or os.getenv("MISTRALAI_API_KEY")
        )
        name = _resolve_model_name(prov, model_name, provider, "mistral-small-latest")
        try:
            from langchain_mistralai import ChatMistralAI
            return ChatMistralAI(
                model=name,
                temperature=temp,
                api_key=mistral_key or None,
                max_retries=retries,
                timeout=tout,
            )
        except ImportError:
            from langchain_openai import ChatOpenAI
            b_url = base_url or os.getenv("MISTRAL_BASE_URL") or settings.MISTRAL_BASE_URL or "https://api.mistral.ai/v1"
            return ChatOpenAI(
                model=name,
                temperature=temp,
                api_key=mistral_key or None,
                base_url=b_url,
                max_retries=retries,
                timeout=tout,
            )

    # 7. 9Router (Local OpenAI-compatible AI gateway)
    elif prov == "9router":
        raw_key = (
            os.environ["NINEROUTER_API_KEY"]
            if "NINEROUTER_API_KEY" in os.environ
            else settings.NINEROUTER_API_KEY
        )
        ninerouter_key = (api_key or raw_key or "").strip() or "9router-local"

        if base_url and base_url.strip():
            b_url = base_url.strip()
        elif "NINEROUTER_BASE_URL" in os.environ:
            b_url = os.environ["NINEROUTER_BASE_URL"].strip() or "http://localhost:20128/v1"
        else:
            b_url = (settings.NINEROUTER_BASE_URL or "http://localhost:20128/v1").strip()

        name = _resolve_model_name(
            prov,
            model_name,
            provider,
            default_model="gemini/gemini-3.5-flash-lite",
            provider_specific_env_key="NINEROUTER_MODEL",
            provider_specific_setting=settings.NINEROUTER_MODEL,
        )
        NineRouterChatOpenAI = _get_ninerouter_chat_cls()
        return NineRouterChatOpenAI(
            model=name,
            temperature=temp,
            api_key=ninerouter_key,
            base_url=b_url,
            max_retries=retries,
            timeout=tout,
        )

    # 8. Mock / Disabled fallback
    elif prov == "mock":
        return None

    else:
        raise ValueError(
            f"Unsupported LLM provider: '{prov}'. Supported options: 'gemini', 'openai', 'openrouter', 'anthropic', 'groq', 'mistral', '9router', 'mock'."
        )


def get_active_llm_info() -> tuple[str, Optional[str]]:
    """Return canonical (provider, model_name) for the currently configured LLM runtime."""
    prov = _canonical_provider(os.getenv("LLM_PROVIDER") or settings.LLM_PROVIDER or "gemini")
    if prov == "mock":
        return "mock", None
    defaults = {
        "gemini": "gemini-2.5-flash",
        "openai": "gpt-4o-mini",
        "openrouter": "google/gemini-2.0-flash-001",
        "anthropic": "claude-3-5-haiku-latest",
        "groq": "llama-3.3-70b-versatile",
        "mistral": "mistral-small-latest",
        "9router": "gemini/gemini-3.5-flash-lite",
    }
    if prov == "9router":
        model_name = _resolve_model_name(
            prov,
            None,
            None,
            default_model=defaults["9router"],
            provider_specific_env_key="NINEROUTER_MODEL",
            provider_specific_setting=settings.NINEROUTER_MODEL,
        )
        return prov, model_name
    if prov in defaults:
        model_name = _resolve_model_name(prov, None, None, default_model=defaults[prov])
        return prov, model_name
    return prov or "unknown", (os.getenv("LLM_MODEL") or settings.LLM_MODEL or None)


def is_llm_configured() -> bool:
    """
    Check if an active LLM provider has its corresponding API key set and is not in mock mode.
    """
    if os.getenv("TESTING") == "1":
        return False

    prov = _canonical_provider(os.getenv("LLM_PROVIDER") or settings.LLM_PROVIDER or "gemini")
    if prov == "gemini":
        return bool(os.getenv("GEMINI_API_KEY") or settings.GEMINI_API_KEY or os.getenv("GOOGLE_API_KEY"))
    elif prov == "openai":
        return bool(os.getenv("OPENAI_API_KEY") or settings.OPENAI_API_KEY)
    elif prov == "openrouter":
        return bool(os.getenv("OPENROUTER_API_KEY") or settings.OPENROUTER_API_KEY or os.getenv("OPENAI_API_KEY"))
    elif prov == "anthropic":
        return bool(os.getenv("ANTHROPIC_API_KEY") or settings.ANTHROPIC_API_KEY)
    elif prov == "groq":
        return bool(os.getenv("GROQ_API_KEY") or settings.GROQ_API_KEY)
    elif prov == "mistral":
        return bool(os.getenv("MISTRAL_API_KEY") or settings.MISTRAL_API_KEY or os.getenv("MISTRALAI_API_KEY"))
    elif prov == "9router":
        b_url = (
            os.environ["NINEROUTER_BASE_URL"]
            if "NINEROUTER_BASE_URL" in os.environ
            else settings.NINEROUTER_BASE_URL
        )
        api_k = (
            os.environ["NINEROUTER_API_KEY"]
            if "NINEROUTER_API_KEY" in os.environ
            else settings.NINEROUTER_API_KEY
        )
        return bool((b_url and b_url.strip()) or (api_k and api_k.strip()))
    return False


# Default initialized model instance for singleton backward compatibility
try:
    model = get_llm_model()
except Exception:
    model = None

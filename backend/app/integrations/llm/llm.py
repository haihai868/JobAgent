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
      - 'mock': None (for headless unit testing without API keys)
    """
    prov = (provider or os.getenv("LLM_PROVIDER") or settings.LLM_PROVIDER or "gemini").lower().strip()
    temp = temperature if temperature is not None else float(os.getenv("LLM_TEMPERATURE", settings.LLM_TEMPERATURE))
    tout = timeout if timeout is not None else int(os.getenv("LLM_TIMEOUT", settings.LLM_TIMEOUT))
    retries = max_retries if max_retries is not None else int(os.getenv("LLM_MAX_RETRIES", settings.LLM_MAX_RETRIES))

    # 1. Gemini
    if prov in {"gemini", "google"}:
        gemini_key = (
            api_key
            or os.getenv("GEMINI_API_KEY")
            or settings.GEMINI_API_KEY
            or os.getenv("GOOGLE_API_KEY")
        )
        if gemini_key and not os.getenv("GOOGLE_API_KEY"):
            os.environ["GOOGLE_API_KEY"] = gemini_key

        name = model_name or os.getenv("LLM_MODEL") or settings.LLM_MODEL or "gemini-2.5-flash"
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
        name = model_name or os.getenv("LLM_MODEL") or settings.LLM_MODEL or "gpt-4o-mini"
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
    elif prov in {"openrouter", "open_router"}:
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
        name = model_name or os.getenv("LLM_MODEL") or settings.LLM_MODEL or "google/gemini-2.5-flash"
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
    elif prov in {"anthropic", "claude"}:
        anthropic_key = api_key or os.getenv("ANTHROPIC_API_KEY") or settings.ANTHROPIC_API_KEY
        name = model_name or os.getenv("LLM_MODEL") or settings.LLM_MODEL or "claude-3-5-haiku-20241022"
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
        name = model_name or os.getenv("LLM_MODEL") or settings.LLM_MODEL or "llama-3.1-8b-instant"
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
    elif prov in {"mistral", "mistralai"}:
        mistral_key = (
            api_key
            or os.getenv("MISTRAL_API_KEY")
            or settings.MISTRAL_API_KEY
            or os.getenv("MISTRALAI_API_KEY")
        )
        name = model_name or os.getenv("LLM_MODEL") or settings.LLM_MODEL or "mistral-small-latest"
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

    # 7. Mock / Disabled fallback
    elif prov == "mock":
        return None

    else:
        raise ValueError(
            f"Unsupported LLM provider: '{prov}'. Supported options: 'gemini', 'openai', 'openrouter', 'anthropic', 'groq', 'mistral', 'mock'."
        )


def is_llm_configured() -> bool:
    """
    Check if an active LLM provider has its corresponding API key set and is not in mock mode.
    """
    if os.getenv("TESTING") == "1":
        return False

    prov = (os.getenv("LLM_PROVIDER") or settings.LLM_PROVIDER or "gemini").lower().strip()
    if prov in {"gemini", "google"}:
        return bool(os.getenv("GEMINI_API_KEY") or settings.GEMINI_API_KEY or os.getenv("GOOGLE_API_KEY"))
    elif prov == "openai":
        return bool(os.getenv("OPENAI_API_KEY") or settings.OPENAI_API_KEY)
    elif prov in {"openrouter", "open_router"}:
        return bool(os.getenv("OPENROUTER_API_KEY") or settings.OPENROUTER_API_KEY or os.getenv("OPENAI_API_KEY"))
    elif prov in {"anthropic", "claude"}:
        return bool(os.getenv("ANTHROPIC_API_KEY") or settings.ANTHROPIC_API_KEY)
    elif prov == "groq":
        return bool(os.getenv("GROQ_API_KEY") or settings.GROQ_API_KEY)
    elif prov in {"mistral", "mistralai"}:
        return bool(os.getenv("MISTRAL_API_KEY") or settings.MISTRAL_API_KEY or os.getenv("MISTRALAI_API_KEY"))
    return False


# Default initialized model instance for singleton backward compatibility
try:
    model = get_llm_model()
except Exception:
    model = None

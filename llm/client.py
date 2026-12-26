import logging

import config

log = logging.getLogger(__name__)


class LLMError(Exception):
    """Gemini unavailable, misconfigured, or returned something unusable. Message is user-safe."""


def get_llm():
    if not config.GEMINI_API_KEY:
        raise LLMError("GEMINI_API_KEY is not set. Add it to your .env file.")
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=config.GEMINI_MODEL, google_api_key=config.GEMINI_API_KEY, temperature=0
    )


def ask_llm(prompt: str) -> str:
    try:
        return str(get_llm().invoke(prompt).content)
    except LLMError:
        raise
    except Exception as e:
        log.exception("Gemini request failed")
        raise LLMError("Gemini request failed (see server log). Check key, model name and quota.") from e

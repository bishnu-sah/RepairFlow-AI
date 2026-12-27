from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import settings


@lru_cache(maxsize=1)
def get_llm() -> ChatGoogleGenerativeAI:

    if not settings.GOOGLE_API_KEY:
        raise ValueError(
            "GOOGLE_API_KEY is missing from the .env file"
        )

    return ChatGoogleGenerativeAI(
        model=settings.LLM_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
        timeout=30,
        max_retries=2
    )
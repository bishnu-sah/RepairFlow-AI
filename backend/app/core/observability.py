import os
import logging

from app.core.config import settings


logger = logging.getLogger(__name__)


def configure_langsmith() -> bool:

    if not settings.LANGSMITH_TRACING:

        os.environ["LANGSMITH_TRACING"] = "false"

        logger.info("LangSmith tracing is disabled")

        return False

    if not settings.LANGSMITH_API_KEY:

        os.environ["LANGSMITH_TRACING"] = "false"

        logger.warning("LangSmith API key is missing")

        return False

    os.environ["LANGSMITH_TRACING"] = "true"

    os.environ["LANGSMITH_API_KEY"] = (
        settings.LANGSMITH_API_KEY
    )

    os.environ["LANGSMITH_PROJECT"] = (
        settings.LANGSMITH_PROJECT
    )

    os.environ["LANGSMITH_ENDPOINT"] = (
        settings.LANGSMITH_ENDPOINT
    )

    logger.info(
        "LangSmith configured for project: %s",
        settings.LANGSMITH_PROJECT
    )

    return True
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):

    # =====================================
    # APPLICATION CONFIGURATION
    # =====================================

    APP_NAME: str = "RepairFlow AI"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # =====================================
    # POSTGRESQL
    # =====================================

    DATABASE_URL: str

    # =====================================
    # MONGODB
    # =====================================

    MONGODB_URL: str
    MONGODB_DATABASE: str

    # =====================================
    # EMBEDDING MODEL
    # =====================================

    EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIMENSIONS: int = 768

    # =====================================
    # QDRANT VECTOR DATABASE
    # =====================================

    QDRANT_URL: str
    QDRANT_COLLECTION: str

    # =====================================
    # RAG CONFIGURATION
    # =====================================

    RAG_TOP_K: int = 3
    RAG_SCORE_THRESHOLD: float = 0.60

    # =====================================
    # GOOGLE GEMINI LLM
    # =====================================

    GOOGLE_API_KEY: str = ""
    LLM_MODEL: str = "gemini-3.5-flash-lite"

    # =====================================
    # LANGSMITH OBSERVABILITY
    # =====================================

    LANGSMITH_TRACING: bool = False
    LANGSMITH_API_KEY: str = ""
    LANGSMITH_PROJECT: str = "repairflow-ai"
    LANGSMITH_ENDPOINT: str = (
        "https://aws.api.smith.langchain.com"
    )

    # =====================================
    # TWILIO CONFIGURATION
    # =====================================

    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_PHONE_NUMBER: str = ""

    # =====================================
    # CALL CONFIGURATION
    # =====================================

    CALL_MODE: str = "simulation"

    # =====================================
    # ENVIRONMENT FILE CONFIGURATION
    # =====================================

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


# Initialize application settings
settings = Settings()
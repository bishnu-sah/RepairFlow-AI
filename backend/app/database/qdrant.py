from qdrant_client import QdrantClient

from app.core.config import settings


qdrant_client = QdrantClient(
    url=settings.QDRANT_URL,
    timeout=10
)


def get_qdrant_client():
    return qdrant_client


def check_qdrant_connection():
    qdrant_client.get_collections()

    return True
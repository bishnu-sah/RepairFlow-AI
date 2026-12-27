from functools import lru_cache

from qdrant_client import models

from langchain_qdrant import QdrantVectorStore

from app.core.config import settings
from app.core.embeddings import get_embeddings
from app.database.qdrant import get_qdrant_client


def initialize_collection() -> None:

    client = get_qdrant_client()

    collection_name = settings.QDRANT_COLLECTION

    if not client.collection_exists(collection_name):

        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(
                size=settings.EMBEDDING_DIMENSIONS,
                distance=models.Distance.COSINE
            )
        )

        print(
            f"Collection created: {collection_name}"
        )

    else:

        collection = client.get_collection(
            collection_name
        )

        vectors = collection.config.params.vectors

        if not isinstance(vectors, models.VectorParams):

            raise ValueError(
                "Unexpected vector configuration"
            )

        if vectors.size != settings.EMBEDDING_DIMENSIONS:

            raise ValueError(
                "Embedding dimension mismatch"
            )

        if vectors.distance != models.Distance.COSINE:

            raise ValueError(
                "Vector distance configuration mismatch"
            )

        print(
            f"Collection already exists: {collection_name}"
        )


@lru_cache(maxsize=1)
def get_vector_store() -> QdrantVectorStore:

    initialize_collection()

    return QdrantVectorStore(
        client=get_qdrant_client(),
        collection_name=settings.QDRANT_COLLECTION,
        embedding=get_embeddings()
    )
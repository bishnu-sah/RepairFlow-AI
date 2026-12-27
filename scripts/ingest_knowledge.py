import sys
import uuid

from pathlib import Path


BACKEND_DIR = (
    Path(__file__).resolve().parents[1]
    / "backend"
)

sys.path.insert(0, str(BACKEND_DIR))


from app.core.config import settings

from app.services.knowledge_loader import (
    KnowledgeLoader
)

from app.database.vector_store import (
    get_vector_store
)

from app.database.qdrant import (
    get_qdrant_client
)


def main():

    print("=" * 50)
    print("REPAIRFLOW AI - KNOWLEDGE INGESTION")
    print("=" * 50)

    # Load documents
    documents = KnowledgeLoader.load_all_documents()

    print(f"\nDocuments loaded: {len(documents)}")

    # Generate deterministic document IDs
    ids = [
        str(
            uuid.uuid5(
                uuid.NAMESPACE_URL,
                (
                    f"repairflow:"
                    f"{doc.metadata['document_id']}"
                )
            )
        )
        for doc in documents
    ]

    if len(ids) != len(set(ids)):

        raise ValueError(
            "Duplicate knowledge document IDs detected"
        )

    # Initialize vector store
    vector_store = get_vector_store()

    print("\nVector store initialized")

    # Generate embeddings and store documents
    stored_ids = vector_store.add_documents(
        documents=documents,
        ids=ids
    )

    print(
        f"\nDocuments upserted: {len(stored_ids)}"
    )

    # Verify stored vectors
    client = get_qdrant_client()

    collection = client.get_collection(
        settings.QDRANT_COLLECTION
    )

    count = client.count(
        collection_name=settings.QDRANT_COLLECTION,
        exact=True
    )

    print("\nCollection information:")

    print(
        f"Collection: {settings.QDRANT_COLLECTION}"
    )

    print(
        f"Total points: {count.count}"
    )

    print(
        f"Status: {collection.status}"
    )

    # Verify semantic retrieval
    query = "How much does AC cleaning cost?"

    results = (
        vector_store.similarity_search_with_score(
            query=query,
            k=3
        )
    )

    print("\nTest query:")
    print(query)

    print("\nTop 3 retrieved documents:")

    for index, (document, score) in enumerate(
        results, start=1
    ):

        print(f"\nResult {index}")

        print(f"Similarity: {score:.4f}")

        print(
            f"Source: {document.metadata['source']}"
        )

        print(document.page_content)

    print("\n" + "=" * 50)
    print("KNOWLEDGE INGESTION COMPLETED")
    print("=" * 50)


if __name__ == "__main__":
    main()
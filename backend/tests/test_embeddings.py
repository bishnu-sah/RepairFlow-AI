import math

from app.core.embeddings import get_embeddings
from app.core.config import settings


def cosine_similarity(vector_a, vector_b):

    dot_product = sum(
        a * b for a, b in zip(vector_a, vector_b)
    )

    norm_a = math.sqrt(
        sum(a * a for a in vector_a)
    )

    norm_b = math.sqrt(
        sum(b * b for b in vector_b)
    )

    return dot_product / (norm_a * norm_b)


def main():

    embeddings = get_embeddings()

    print("Embedding initialization: PASSED")

    query = "How much does AC cleaning cost?"

    documents = [
        "AC cleaning service costs INR 599.",
        "Our technicians work between 9 AM and 6 PM.",
        "The capital of France is Paris."
    ]

    # Generate query embedding
    query_vector = embeddings.embed_query(query)

    print("Query embedding generation: PASSED")

    # Generate document embeddings
    document_vectors = embeddings.embed_documents(
        documents
    )

    print("Document embedding generation: PASSED")

    # Validate dimensions
    expected_dimensions = settings.EMBEDDING_DIMENSIONS

    assert len(query_vector) == expected_dimensions

    assert all(
        len(vector) == expected_dimensions
        for vector in document_vectors
    )

    print("Embedding dimension validation: PASSED")

    print("\nEmbedding model:")
    print(settings.EMBEDDING_MODEL)

    print("\nVector dimensions:")
    print(len(query_vector))

    print("\nFirst 10 vector values:")
    print(query_vector[:10])

    print("\nQuery:")
    print(query)

    print("\nSimilarity results:")

    scores = []

    for document, vector in zip(
        documents, document_vectors
    ):

        score = cosine_similarity(
            query_vector, vector
        )

        scores.append(score)

        print(f"\nDocument: {document}")
        print(f"Similarity: {score:.4f}")

    assert scores[0] > scores[1]
    assert scores[0] > scores[2]

    print("\nSemantic similarity validation: PASSED")

    print("-" * 45)

    print("ALL EMBEDDING TESTS PASSED")


if __name__ == "__main__":
    main()
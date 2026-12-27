import logging

from app.core.config import settings
from app.core.llm import get_llm

from app.database.vector_store import (
    get_vector_store
)

from app.prompts.rag_prompt import rag_prompt

from app.schemas.rag_schema import (
    RAGAnswer,
    RAGResponse,
    RetrievedDocument
)


logger = logging.getLogger(__name__)


class RAGService:

    @staticmethod
    def retrieve_documents(
        query: str
    ) -> list[RetrievedDocument]:

        vector_store = get_vector_store()

        results = (
            vector_store.similarity_search_with_score(
                query=query,
                k=settings.RAG_TOP_K,
                score_threshold=settings.RAG_SCORE_THRESHOLD
            )
        )

        documents = []

        for document, score in results:

            documents.append(
                RetrievedDocument(
                    document_id=document.metadata[
                        "document_id"
                    ],
                    source=document.metadata["source"],
                    content=document.page_content,
                    score=float(score)
                )
            )

        return documents

    @staticmethod
    def build_context(
        documents: list[RetrievedDocument]
    ) -> str:

        context_parts = []

        for document in documents:

            context_parts.append(
                f"Document ID: {document.document_id}\n"
                f"Source: {document.source}\n"
                f"Content:\n{document.content}"
            )

        return "\n\n---\n\n".join(context_parts)

    @staticmethod
    def fallback_response(
        query: str,
        reason: str,
        documents: list[RetrievedDocument] | None = None,
        language: str = "en"
    ) -> RAGResponse:

        if language in ("hi", "mixed"):

            answer = (
                "Maaf kijiye, mere paas iski "
                "confirmed information nahi hai. "
                "Hamari support team aapki madad karegi."
            )

        else:

            answer = (
                "I'm sorry, I don't have confirmed "
                "information about that. "
                "Our support team can assist you."
            )

        return RAGResponse(
            query=query,
            answer=answer,
            answer_found=False,
            requires_human=True,
            source_ids=[],
            retrieved_documents=documents or [],
            escalation_reason=reason
        )

    @classmethod
    def answer_question(
        cls,
        query: str,
        language: str = "en"
    ) -> RAGResponse:

        query = query.strip()

        if not query:

            raise ValueError(
                "RAG query cannot be empty"
            )

        documents = []

        try:

            # Step 1: Retrieve relevant documents
            documents = cls.retrieve_documents(query)

            if not documents:

                return cls.fallback_response(
                    query=query,
                    reason="No relevant knowledge found",
                    language=language
                )

            # Step 2: Build context
            context = cls.build_context(documents)

            # Step 3: Initialize structured LLM
            structured_llm = (
                get_llm().with_structured_output(
                    RAGAnswer
                )
            )

            # Step 4: Create LangChain pipeline
            chain = rag_prompt | structured_llm

            # Step 5: Generate answer
            result = chain.invoke(
                {
                    "question": query,
                    "context": context,
                    "language": language
                }
            )

            if result is None:

                return cls.fallback_response(
                    query=query,
                    reason="LLM returned an empty response",
                    documents=documents,
                    language=language
                )

            result = RAGAnswer.model_validate(result)

            # Step 6: Check answer availability
            if not result.answer_found:

                return cls.fallback_response(
                    query=query,
                    reason="Knowledge base cannot answer the question",
                    documents=documents,
                    language=language
                )

            # Step 7: Validate source IDs
            valid_source_ids = {
                document.document_id
                for document in documents
            }

            if (
                not result.source_ids
                or not set(result.source_ids).issubset(
                    valid_source_ids
                )
                or not result.answer.strip()
            ):

                return cls.fallback_response(
                    query=query,
                    reason="Answer source validation failed",
                    documents=documents,
                    language=language
                )

            # Step 8: Return validated response
            return RAGResponse(
                query=query,
                answer=result.answer,
                answer_found=True,
                requires_human=False,
                source_ids=result.source_ids,
                retrieved_documents=documents
            )

        except Exception:

            logger.exception(
                "RAG question answering failed"
            )

            return cls.fallback_response(
                query=query,
                reason="Knowledge retrieval or generation failed",
                documents=documents,
                language=language
            )
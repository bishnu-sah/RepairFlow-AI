from pydantic import BaseModel, Field


class RAGAnswer(BaseModel):

    answer: str = Field(
        description="Answer based only on provided context"
    )

    answer_found: bool = Field(
        description="Whether the context supports the answer"
    )

    source_ids: list[str] = Field(
        default_factory=list,
        description="Document IDs supporting the answer"
    )


class RetrievedDocument(BaseModel):

    document_id: str

    source: str

    content: str

    score: float


class RAGResponse(BaseModel):

    query: str

    answer: str

    answer_found: bool

    requires_human: bool

    source_ids: list[str] = Field(
        default_factory=list
    )

    retrieved_documents: list[RetrievedDocument] = Field(
        default_factory=list
    )

    escalation_reason: str | None = None
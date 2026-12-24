from typing import Any

from pydantic import BaseModel, Field


class RecommendationsRequest(BaseModel):
    analysis_id: str | None = Field(default=None)


class AskQuestionRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)


class RagIndexResponse(BaseModel):
    project_id: str
    total_chunks: int
    counts_by_type: dict[str, int]
    embedding_backend: str


class RagStatusResponse(BaseModel):
    project_id: str
    indexed_chunks: int
    embedding_backend: str
    llm_status: dict[str, Any]


class AskQuestionResponse(BaseModel):
    project_id: str
    question: str
    answer: str
    grounded: bool
    llm_status: dict[str, Any]
    sources: list[dict[str, Any]] = []

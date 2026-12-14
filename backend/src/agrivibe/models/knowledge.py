"""Bodies for POST /documents and POST /search."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from agrivibe.db.vectorstore import Category

DocumentStatus = Literal["current", "old"]


class IndexResponse(BaseModel):
    """The result of indexing one PDF."""

    doc_id: str
    filename: str
    category: Category
    pages: int
    chunks: int


class SearchRequest(BaseModel):
    """A search with optional category, reranking, and historical inclusion."""

    query: str = Field(min_length=1)
    category: Category | None = None
    k: int = Field(default=4, ge=1, le=20)
    rerank: bool = Field(
        default=True, description="Re-score the vector hits with the cross-encoder. False keeps vector order."
    )
    include_old: bool = Field(
        default=False,
        description="Include old documents in addition to current ones.",
    )
    as_of: date | None = Field(
        default=None,
        description="Historical cutoff date in YYYY-MM-DD format.",
    )

    @model_validator(mode="after")
    def validate_historical_search(self):
        """Require historical mode when a cutoff date is supplied."""
        if self.as_of is not None and not self.include_old:
            raise ValueError(
                "as_of requires include_old=True for historical retrieval."
            )
        return self


class Source(BaseModel):
    """A retrieved chunk and where it came from."""

    id: str
    source: str
    page: int
    category: Category
    text: str
    rerank_score: float | None = Field(
        default=None, description="The cross-encoder's score for this chunk. None when reranking is off."
    )
    doc_id: str | None = None
    status: DocumentStatus | None = None
    effective_from: date | None = None
    effective_until: date | None = None


class SearchHit(Source):
    """A search result: a chunk plus its similarity score and, if reranked, its rerank score."""

    score: float = Field(description="The vector similarity score from the first stage.")


class SearchResponse(BaseModel):
    """The hits of a search, best match first."""

    hits: list[SearchHit]


class DocumentVersion(BaseModel):
    """Version metadata supplied when indexing a PDF."""

    status: DocumentStatus
    effective_from: date
    effective_until: date | None = None

    @model_validator(mode="after")
    def validate_validity_period(self):
        """Require the end of a validity period to follow its start."""
        if (
            self.effective_until is not None
            and self.effective_until <= self.effective_from
        ):
            raise ValueError(
                "effective_until must be later than effective_from."
            )
        return self
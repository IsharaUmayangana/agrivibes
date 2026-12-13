from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from pydantic import ValidationError

from agrivibe.db.vectorstore import Category
from agrivibe.dependencies import get_knowledge_service
from agrivibe.models.knowledge import DocumentVersion, IndexResponse, SearchRequest, SearchResponse
from agrivibe.service.knowledge import KnowledgeService

router = APIRouter(tags=["knowledge"])

Service = Annotated[KnowledgeService, Depends(get_knowledge_service)]


@router.post("/documents", status_code=201)
def index_document(
    file: UploadFile,
    category: Annotated[Category, Form()],
    service: Service,
    status: Annotated[str | None, Form()] = None,
    effective_from: Annotated[str | None, Form()] = None,
    effective_until: Annotated[str | None, Form()] = None,
) -> IndexResponse:
    """Upload a PDF. It is split into chunks, embedded, and stored in Pinecone."""

    filename = file.filename or ""

    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=415,
            detail="Only PDF files can be indexed."
        )

    # During migration, legacy uploads remain supported.
    # New version-aware uploads must provide both fields.
    if (status is None) != (effective_from is None):
        raise HTTPException(
            status_code=422,
            detail="status and effective_from must be supplied together."
        )

    if effective_until is not None and status is None:
        raise HTTPException(
            status_code=422,
            detail="effective_until requires document version metadata.",
        )

    version = None

    if status is not None:
        try:
            version = DocumentVersion(
                status=status,
                effective_from=effective_from,
                effective_until=effective_until,
            )
        except ValidationError as error:
            raise HTTPException(
                status_code=422,
                detail=error.errors(
                    include_context=False,
                    include_input=False,
                    include_url=False,
                ),
            ) from error

    try:
        return service.index_pdf(
            filename,
            file.file.read(),
            category,
            version=version,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error


@router.post("/search")
def search(request: SearchRequest, service: Service) -> SearchResponse:
    """Vector search, then rerank. No chat model involved. Useful for checking what retrieval returns."""
    return service.search(
        request.query,
        request.k,
        request.category,
        request.rerank,
        include_old=request.include_old,
        as_of=request.as_of,
    )

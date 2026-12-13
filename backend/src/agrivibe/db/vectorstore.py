from datetime import date
from typing import Literal

from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStore
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone, ServerlessSpec

from agrivibe.config import Settings
from agrivibe.core.reranker import Reranker, rerank

# The three document classes FieldOracle serves. Every chunk stores one of these
# in its metadata, so a search can be limited to a single class.
Category = Literal["cultivation_guide", "policy", "farm_record"]


def create_vector_store(settings: Settings) -> PineconeVectorStore:
    """Connects to the Pinecone index, creating it on first run.

    The index dimension must match the embedding model, so changing
    `EMBEDDING_MODEL` to one with a different size needs a new index.

    Args:
        settings: Application settings with the API keys and index details.

    Returns:
        A vector store that embeds text with OpenAI and stores it in Pinecone.
    """
    embeddings = OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.openai_api_key,
    )

    pc = Pinecone(api_key=settings.pinecone_api_key.get_secret_value())
    if not pc.has_index(settings.pinecone_index):
        pc.create_index(
            name=settings.pinecone_index,
            dimension=settings.embedding_dimension,
            metric="cosine",
            spec=ServerlessSpec(cloud=settings.pinecone_cloud, region=settings.pinecone_region),
        )

    return PineconeVectorStore(index=pc.Index(settings.pinecone_index), embedding=embeddings)


def search_chunks(
    vector_store: VectorStore,
    query: str,
    k: int,
    category: Category | None = None,
    reranker: Reranker | None = None,
    include_old: bool = False,
    as_of: date | None = None,
) -> list[tuple[Document, float]]:
    """Retrieve and optionally rerank knowledge chunks with version filtering.

    By default, only documents marked as current are eligible for
    retrieval. Historical searches can include both current and old
    documents. Metadata filtering is applied before reranking.

    Args:
        vector_store: The store to search.
        query: The text to search for.
        k: The number of chunks to return.
        category: If set, only chunks tagged with this category are searched.
        reranker: If set, re-scores the shortlist. Each returned chunk then
            carries a `rerank_score` in its metadata.
        include_old: Whether to include historical documents alongside
            current ones. Defaults to False. Only explicitly versioned
            documents are eligible for retrieval.
        as_of: Optional historical cutoff. Only documents effective on
            or before this date are eligible; requires include_old=True.

    Returns:
        Up to k (document, similarity score) pairs, best match first.

    Notes:
        Documents without version metadata are excluded from both
        current and historical searches. The as_of filter checks when
        a document became effective, but does not establish when it
        was superseded or ceased to apply.
    """

    if as_of is not None and not include_old:
        raise ValueError(
            "as_of requires include_old=True for historical retrieval."
        )

    search_filter = {}

    if category:
        search_filter["category"] = category

    if include_old:
        search_filter["status"] = {
            "$in": ["current", "old"]
        }
    else:
        search_filter["status"] = "current"

    if as_of is not None:
        search_filter["effective_from_date"] = {
            "$lte": int(as_of.strftime("%Y%m%d"))
        }

    fetch_k = max(reranker.candidates, k) if reranker else k

    hits = vector_store.similarity_search_with_score(
        query,
        k=fetch_k,
        filter=search_filter or None,
    )

    return rerank(reranker, query, hits, k)

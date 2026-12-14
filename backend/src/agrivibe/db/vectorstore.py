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


def create_vector_store(settings: Settings, *, namespace: str | None = None,) -> PineconeVectorStore:
    """Connects to the Pinecone index, creating it on first run.

    The index dimension must match the embedding model, so changing
    `EMBEDDING_MODEL` to one with a different size needs a new index.

    Args:
        settings: Application settings with the API keys and index details.
        namespace: The namespace to use for the vector store.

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

    namespace_kwargs = (
        {"namespace": namespace}
        if namespace is not None
        else {}
    )

    return PineconeVectorStore(index=pc.Index(settings.pinecone_index), embedding=embeddings, **namespace_kwargs,)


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
        as_of: Optional historical date. Excludes documents not yet
            effective or with a known validity end on or before this
            date. Requires include_old=True.

    Returns:
        Up to k (document, similarity score) pairs, best match first.

    Notes:
        Documents without version metadata are excluded from both
        current and historical searches. The as_of filter checks when
        a document became effective, but does not establish when it
        was superseded or ceased to apply.
        Missing end dates mean unknown validity, not confirmed ongoing validity.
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
        cutoff = int(as_of.strftime("%Y%m%d"))

        # All constraints must hold before vector similarity ranking.
        conditions = [
            {key: value}
            for key, value in search_filter.items()
        ]

        conditions.extend([
            {
                "effective_from_date": {
                    "$lte": cutoff,
                }
            },
            {
                "$or": [
                    {
                        "effective_until_date": {
                            "$gt": cutoff,
                        }
                    },
                    {
                        "effective_until_date": {
                            "$exists": False,
                        }
                    },
                ]
            },
        ])
        search_filter = {"$and": conditions}

    fetch_k = max(reranker.candidates, k) if reranker else k

    hits = vector_store.similarity_search_with_score(
        query,
        k=fetch_k,
        filter=search_filter or None,
    )

    return rerank(reranker, query, hits, k)

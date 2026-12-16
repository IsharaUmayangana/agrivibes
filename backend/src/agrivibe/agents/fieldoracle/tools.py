from datetime import date

from langchain.tools import BaseTool, tool
from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStore

from agrivibe.core.reranker import Reranker
from agrivibe.db.vectorstore import Category, search_chunks


def format_passages(docs: list[Document]) -> str:
    """Formats retrieved chunks as text for the model to read.

    Args:
        docs: The retrieved chunks.

    Returns:
        One block per chunk, headed by `[id] source, page N`, followed
        by available document ID, status, effective date, optional validity end date,
        and passage text. The record ID remains available for exact citations.
    """
    if not docs:
        return "No passages found."
    blocks = []
    for doc in docs:
        meta = doc.metadata

        header = f"[{doc.id}] {meta['source']}, page {meta['page']}"

        version_details = []

        if doc_id := meta.get("doc_id"):
            version_details.append(f"Document ID: {doc_id}")

        if status := meta.get("status"):
            version_details.append(f"Status: {status}")

        if effective_from := meta.get("effective_from"):
            version_details.append(f"Effective from: {effective_from}")

        if effective_until := meta.get("effective_until"):
            version_details.append(f"Effective until (exclusive): {effective_until}")

        blocks.append(
            "\n".join(
                [
                    header,
                    *version_details,
                    doc.page_content,
                ]
            )
        )

    return "\n\n".join(blocks)


def make_search_tool(vector_store: VectorStore, k: int, reranker: Reranker | None = None) -> BaseTool:
    """Wraps the vector store search as a tool the agent can call.

    Args:
        vector_store: The store to search.
        k: The number of passages each search returns.
        reranker: Re-scores the vector hits before the best k are kept. None turns reranking off.

    Returns:
        The `search_knowledge` tool.
    """

    @tool(response_format="content_and_artifact", parse_docstring=True)
    def search_knowledge(
        query: str,
        category: Category | None = None,
        include_old: bool = False,
        as_of: date | None = None,
    ) -> tuple[str, list[Document]]:
        """Search the FieldOracle knowledge base for passages about a question.

        Args:
            query: What to search for, written as a short search query, not the farmer's full message.
            category: Limit the search to one document class. cultivation_guide covers how to grow a
                crop. policy covers government circulars, subsidies and mandates. farm_record covers
                what happened on a specific registered field. Leave empty to search everything.
            include_old: Set True for ANY question about a past date,
                previous growing season, old circular, superseded policy,
                or historical farm record, even when the user does not
                explicitly say "old". Set False for current or undated
                questions. When True, both old and current documents
                may be retrieved, subject to temporal filtering.

            as_of: Historical cutoff date in YYYY-MM-DD format.
                Requires include_old=True. Documents must have become
                effective by this date and must not have reached their
                recorded effective_until date. Omit when no reliable
                historical cutoff can be determined.

        Returns:
            The passages as text for the model, and the documents themselves as the artifact.
        """
        docs = [
            doc
            for doc, _score in search_chunks(
                vector_store,
                query,
                k,
                category,
                reranker,
                include_old=include_old,
                as_of=as_of,
            )
        ]

        # The model reads the text. The documents ride along as the artifact, in reranked
        # order, so the service can return the cited passages without searching again.
        return format_passages(docs), docs

    return search_knowledge

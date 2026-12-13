from langchain_core.documents import Document

from agrivibe.db.vectorstore import search_chunks


def test_default_search_excludes_old_documents(vector_store):
    vector_store.add_documents([
        Document(
            id="old-policy",
            page_content="Previous fictional fertilizer subsidy policy.",
            metadata={
                "category": "policy",
                "status": "old",
            },
        ),
        Document(
            id="current-policy",
            page_content="Current fictional fertilizer subsidy policy.",
            metadata={
                "category": "policy",
                "status": "current",
            },
        ),
    ])

    hits = search_chunks(
        vector_store,
        query="fertilizer subsidy policy",
        k=10,
    )

    ids = {doc.id for doc, _ in hits}

    assert ids == {"current-policy"}


def test_historical_search_can_include_old_documents(vector_store):
    vector_store.add_documents([
        Document(
            id="old-policy",
            page_content="Previous fictional fertilizer subsidy policy.",
            metadata={
                "category": "policy",
                "status": "old",
            },
        ),
        Document(
            id="current-policy",
            page_content="Current fictional fertilizer subsidy policy.",
            metadata={
                "category": "policy",
                "status": "current",
            },
        ),
    ])

    hits = search_chunks(
        vector_store,
        query="fertilizer subsidy policy",
        k=10,
        include_old=True,
    )

    ids = {doc.id for doc, _ in hits}

    assert ids == {"old-policy", "current-policy"}
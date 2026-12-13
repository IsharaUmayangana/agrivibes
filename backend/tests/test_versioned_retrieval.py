from datetime import date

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


def test_historical_search_excludes_documents_not_yet_effective(
    vector_store,
):
    vector_store.add_documents([
        Document(
            id="policy-2024",
            page_content="Fictional fertilizer policy from 2024.",
            metadata={
                "category": "policy",
                "status": "old",
                "effective_from": "2024-01-01",
                "effective_from_date": 20240101,
            },
        ),
        Document(
            id="policy-2026",
            page_content="Fictional fertilizer policy from 2026.",
            metadata={
                "category": "policy",
                "status": "current",
                "effective_from": "2026-01-01",
                "effective_from_date": 20260101,
            },
        ),
    ])

    hits = search_chunks(
        vector_store,
        query="fertilizer policy",
        k=10,
        category="policy",
        include_old=True,
        as_of=date(2025, 7, 1),
    )

    ids = {doc.id for doc, _ in hits}

    assert ids == {"policy-2024"}


def test_historical_search_excludes_unversioned_documents(
    vector_store,
):
    vector_store.add_documents([
        Document(
            id="legacy-policy",
            page_content="Fictional policy without version metadata.",
            metadata={"category": "policy"},
        ),
        Document(
            id="old-policy",
            page_content="Fictional historical fertilizer policy.",
            metadata={
                "category": "policy",
                "status": "old",
                "effective_from_date": 20240101,
            },
        ),
    ])

    hits = search_chunks(
        vector_store,
        query="fertilizer policy",
        k=10,
        include_old=True,
    )

    ids = {doc.id for doc, _ in hits}

    assert ids == {"old-policy"}


import pytest


def test_as_of_requires_historical_mode(vector_store):
    with pytest.raises(ValueError, match="include_old=True"):
        search_chunks(
            vector_store,
            query="fertilizer policy",
            k=5,
            as_of=date(2025, 1, 1),
        )
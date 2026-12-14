from langchain_core.documents import Document

from agrivibe.agents.fieldoracle.tools import format_passages
from agrivibe.service.answering import to_source


def versioned_document():
    return Document(
        id="circular-2026-0",
        page_content="Fictional fertilizer guidance.",
        metadata={
            "doc_id": "circular-2026",
            "source": "circular_2026.pdf",
            "page": 1,
            "category": "policy",
            "status": "current",
            "effective_from": "2026-01-01",
        },
    )


def test_passage_includes_document_version_information():
    passage = format_passages([versioned_document()])

    assert "[circular-2026-0]" in passage
    assert "Document ID: circular-2026" in passage
    assert "Status: current" in passage
    assert "Effective from: 2026-01-01" in passage


def test_source_exposes_version_metadata():
    source = to_source(versioned_document())

    assert source.id == "circular-2026-0"
    assert source.doc_id == "circular-2026"
    assert source.status == "current"
    assert source.effective_from.isoformat() == "2026-01-01"


def test_unversioned_document_does_not_invent_metadata():
    document = versioned_document()

    del document.metadata["status"]
    del document.metadata["effective_from"]

    source = to_source(document)

    assert source.status is None
    assert source.effective_from is None

    passage = format_passages([document])

    assert "Status:" not in passage
    assert "Effective from:" not in passage


def test_passage_includes_validity_end_date():
    document = versioned_document()
    document.metadata["effective_until"] = "2027-01-01"

    passage = format_passages([document])

    assert "Effective from: 2026-01-01" in passage
    assert "Effective until (exclusive): 2027-01-01" in passage


def test_source_exposes_validity_end_date():
    document = versioned_document()
    document.metadata["effective_until"] = "2027-01-01"

    source = to_source(document)

    assert source.effective_until.isoformat() == "2027-01-01"
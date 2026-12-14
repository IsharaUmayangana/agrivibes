
"""Verify Case 6 ingestion and historical retrieval in an isolated namespace."""

import json
from datetime import date
from pathlib import Path

from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone

from agrivibe.config import Settings
from agrivibe.db.vectorstore import search_chunks
from agrivibe.service.knowledge import KnowledgeService

NAMESPACE = "agrivibe-case6-integration"
CORPUS = Path(__file__).resolve().parents[2] / "corpus_extra"


def make_store(settings: Settings):
    """Connect to the existing index using only our test namespace."""
    pc = Pinecone(api_key=settings.pinecone_api_key.get_secret_value())

    if not pc.has_index(settings.pinecone_index):
        raise RuntimeError("Configured Pinecone index does not exist.")

    index = pc.Index(settings.pinecone_index)
    embeddings = OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.openai_api_key,
    )

    store = PineconeVectorStore(
        index=index,
        embedding=embeddings,
        namespace=NAMESPACE,
    )
    return index, store


def namespace_count(index):
    """Read the namespace's reported vector count."""
    stats = index.describe_index_stats()
    summary = stats.namespaces.get(NAMESPACE)
    return summary.vector_count if summary else 0


def retrieve_ids(store, query, category, at=None, include_old=True):
    """Run the production retrieval function against Pinecone."""
    hits = search_chunks(
        store,
        query=query,
        k=20,
        category=category,
        include_old=include_old,
        as_of=date.fromisoformat(at) if at else None,
    )
    return {doc.metadata["doc_id"] for doc, _ in hits}


def main():
    """Index twice, inspect metadata, and verify temporal filtering."""
    settings = Settings()
    index, store = make_store(settings)

    service = KnowledgeService(
        store,
        settings.chunk_size,
        settings.chunk_overlap,
        reranker=None,
    )

    manifest = json.loads(
        (CORPUS / "metadata.json").read_text(encoding="utf-8")
    )

    assert len(manifest) == 3

    print("Index:", settings.pinecone_index)
    print("Isolated namespace:", NAMESPACE)
    print("Starting vector count:", namespace_count(index))

    expected_ids = {}

    for upload_number in (1, 2):
        print(f"\nUPLOAD ROUND {upload_number}")

        for entry in manifest:
            filename = entry["filename"]
            data = (CORPUS / filename).read_bytes()

            # Import here to keep the version model near its use.
            from agrivibe.models.knowledge import DocumentVersion

            version = DocumentVersion(
                status=entry["status"],
                effective_from=entry["effective_from"],
                effective_until=entry.get("effective_until"),
            )

            result = service.index_pdf(
                filename,
                data,
                entry["category"],
                version=version,
            )

            print(filename, result.doc_id, result.chunks, "chunks")

            if upload_number == 1:
                expected_ids[filename] = (
                    result.doc_id,
                    result.chunks,
                )
            else:
                assert expected_ids[filename] == (
                    result.doc_id,
                    result.chunks,
                )

    print("\nReported vector count:", namespace_count(index))

    # Verify the actual stored Pinecone metadata for each document.
    for entry in manifest:
        doc_id, _ = expected_ids[entry["filename"]]

        response = index.fetch(
            ids=[f"{doc_id}-0"],
            namespace=NAMESPACE,
        )

        assert f"{doc_id}-0" in response.vectors

        metadata = response.vectors[f"{doc_id}-0"].metadata

        assert metadata["status"] == entry["status"]
        assert metadata["effective_from"] == entry["effective_from"]

        assert metadata["effective_from_date"] == int(
            entry["effective_from"].replace("-", "")
        )

        assert metadata["effective_until"] == entry["effective_until"]
        assert metadata["effective_until_date"] == int(
            entry["effective_until"].replace("-", "")
        )

        print("METADATA PASS:", entry["filename"])

    fertilizer_id = expected_ids[
        "fertiliser_subsidy_circular_2025_old.pdf"
    ][0]

    cultivation_id = expected_ids[
        "paddy_cultivation_guide_2024_old.pdf"
    ][0]

    print("\nHISTORICAL RETRIEVAL")

    # Before the fertilizer circular became effective.
    assert retrieve_ids(
        store, "fertilizer subsidy circular", "policy", "2025-08-31"
    ) == set()

    # Within its documented validity period.
    assert retrieve_ids(
        store, "fertilizer subsidy circular", "policy", "2026-06-01"
    ) == {fertilizer_id}

    # On its exclusive validity end date.
    assert retrieve_ids(
        store, "fertilizer subsidy circular", "policy", "2026-09-01"
    ) == set()

    # Historical cultivation guidance.
    assert retrieve_ids(
        store, "paddy cultivation guidance",
        "cultivation_guide", "2025-06-01"
    ) == {cultivation_id}

    # Current-only retrieval must exclude our historical documents.
    assert retrieve_ids(
        store,
        "fertilizer subsidy circular",
        "policy",
        include_old=False,
    ) == set()

    print("Temporal retrieval: PASS")
    print("Current-only exclusion: PASS")
    print("Document IDs stable across reuploads: PASS")
    print("\nCASE 6 PINECONE INTEGRATION PASSED")


if __name__ == "__main__":
    main()

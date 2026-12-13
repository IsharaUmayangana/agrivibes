
from tests.conftest import SAMPLES, upload


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_index_pdf(client, vector_store):
    response = upload(client, "paddy_cultivation_guide.pdf", "cultivation_guide")

    assert response.status_code == 201
    body = response.json()
    assert body["pages"] == 2
    assert body["chunks"] == len(vector_store.store)


def test_reindexing_the_same_pdf_does_not_duplicate(client, vector_store):
    upload(client, "paddy_cultivation_guide.pdf", "cultivation_guide")
    first = len(vector_store.store)
    upload(client, "paddy_cultivation_guide.pdf", "cultivation_guide")

    assert len(vector_store.store) == first


def test_rejects_non_pdf(client):
    response = client.post(
        "/documents", files={"file": ("notes.txt", b"hello", "text/plain")}, data={"category": "policy"}
    )
    assert response.status_code == 415


def test_search_filters_by_category(client):
    upload(client, "paddy_cultivation_guide.pdf", "cultivation_guide")
    upload(client, "fertiliser_subsidy_circular_2026.pdf", "policy")

    response = client.post("/search", json={"query": "subsidy deadline", "category": "policy", "k": 10})

    hits = response.json()["hits"]
    assert hits
    assert {hit["category"] for hit in hits} == {"policy"}


def test_version_metadata_is_stored_on_every_chunk(client, vector_store):
    filename = "fertiliser_subsidy_circular_2026.pdf"

    with open(SAMPLES / filename, "rb") as file:
        response = client.post(
            "/documents",
            files={"file": (filename, file, "application/pdf")},
            data={
                "category": "policy",
                "status": "current",
                "effective_from": "2026-01-01",
            },
        )

    assert response.status_code == 201

    record = next(iter(vector_store.store.values()))

    print("\nStored record type:", type(record))
    print("Stored record keys:", list(record.keys()))
    print("Metadata:", record.get("metadata"))

    records = list(vector_store.store.values())

    assert records

    for record in records:
        metadata = record["metadata"]
        assert metadata["status"] == "current"
        assert metadata["effective_from"] == "2026-01-01"
        assert metadata["doc_id"] == response.json()["doc_id"]


def test_upload_rejects_incomplete_version_metadata(client):
    filename = "fertiliser_subsidy_circular_2026.pdf"

    with open(SAMPLES / filename, "rb") as file:
        response = client.post(
            "/documents",
            files={"file": (filename, file, "application/pdf")},
            data={
                "category": "policy",
                "status": "current",
            },
        )

    assert response.status_code == 422


def test_upload_rejects_invalid_document_status(client):
    filename = "fertiliser_subsidy_circular_2026.pdf"

    with open(SAMPLES / filename, "rb") as file:
        response = client.post(
            "/documents",
            files={"file": (filename, file, "application/pdf")},
            data={
                "category": "policy",
                "status": "expired",
                "effective_from": "2026-01-01",
            },
        )

    assert response.status_code == 422


def test_reindexing_versioned_pdf_does_not_duplicate(client, vector_store):
    filename = "fertiliser_subsidy_circular_2026.pdf"

    def upload_versioned():
        with open(SAMPLES / filename, "rb") as file:
            return client.post(
                "/documents",
                files={"file": (filename, file, "application/pdf")},
                data={
                    "category": "policy",
                    "status": "current",
                    "effective_from": "2026-01-01",
                },
            )

    first_response = upload_versioned()
    assert first_response.status_code == 201

    first_count = len(vector_store.store)

    second_response = upload_versioned()
    assert second_response.status_code == 201

    assert len(vector_store.store) == first_count
    assert first_response.json()["doc_id"] == second_response.json()["doc_id"]


def test_reupload_updates_document_version_without_duplicates(
    client, vector_store
):
    filename = "fertiliser_subsidy_circular_2026.pdf"

    def upload_with_status(status: str):
        with open(SAMPLES / filename, "rb") as file:
            return client.post(
                "/documents",
                files={
                    "file": (
                        filename,
                        file,
                        "application/pdf",
                    )
                },
                data={
                    "category": "policy",
                    "status": status,
                    "effective_from": "2026-01-01",
                },
            )

    # First upload: current document.
    first = upload_with_status("current")

    assert first.status_code == 201

    original_doc_id = first.json()["doc_id"]
    original_count = len(vector_store.store)

    assert original_count > 0

    for record in vector_store.store.values():
        assert record["metadata"]["status"] == "current"

    # Second upload: same PDF, now historical.
    second = upload_with_status("old")

    assert second.status_code == 201

    # Stable identity, no duplicate chunks.
    assert second.json()["doc_id"] == original_doc_id
    assert len(vector_store.store) == original_count

    # Every existing chunk now has the updated status.
    for record in vector_store.store.values():
        metadata = record["metadata"]

        assert metadata["doc_id"] == original_doc_id
        assert metadata["status"] == "old"
        assert metadata["effective_from"] == "2026-01-01"
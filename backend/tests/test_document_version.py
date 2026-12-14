import pytest
from pydantic import ValidationError

from agrivibe.models.knowledge import DocumentVersion


def test_valid_current_document_metadata():
    version = DocumentVersion(
        status="current",
        effective_from="2026-01-01",
    )

    assert version.status == "current"
    assert version.effective_from.isoformat() == "2026-01-01"


def test_valid_historical_document_metadata():
    version = DocumentVersion(
        status="old",
        effective_from="2024-01-01",
    )

    assert version.status == "old"


@pytest.mark.parametrize(
    "status",
    ["expired", "draft", "latest", ""],
)
def test_invalid_document_status_is_rejected(status):
    with pytest.raises(ValidationError):
        DocumentVersion(
            status=status,
            effective_from="2026-01-01",
        )


def test_invalid_effective_date_is_rejected():
    with pytest.raises(ValidationError):
        DocumentVersion(
            status="current",
            effective_from="not-a-date",
        )


def test_document_accepts_valid_effective_period():
    version = DocumentVersion(
        status="old",
        effective_from="2024-01-01",
        effective_until="2026-01-01",
    )

    assert version.effective_until.isoformat() == "2026-01-01"


def test_document_allows_unspecified_end_date():
    version = DocumentVersion(
        status="current",
        effective_from="2026-01-01",
    )

    assert version.effective_until is None


@pytest.mark.parametrize(
    "end_date",
    ["2023-12-31", "2024-01-01"],
)
def test_document_rejects_invalid_effective_period(end_date):
    with pytest.raises(ValidationError):
        DocumentVersion(
            status="old",
            effective_from="2024-01-01",
            effective_until=end_date,
        )
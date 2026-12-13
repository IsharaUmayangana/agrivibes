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
"""Case 2 configuration contract: sensible defaults and fail-fast validation."""

import pytest
from pydantic import ValidationError

from agrivibe.config import Settings


def make_settings(**overrides):
    return Settings(
        _env_file=None,
        openai_api_key="test-openai",
        pinecone_api_key="test-pinecone",
        **overrides,
    )


def test_case2_defaults():
    settings = make_settings()
    assert settings.specialist_timeout_s == 8.0
    assert settings.tool_cache_ttl_s == 60.0


@pytest.mark.parametrize(
    "field,value",
    [("specialist_timeout_s", 0), ("specialist_timeout_s", -2),
     ("tool_cache_ttl_s", 0), ("tool_cache_ttl_s", -5)],
)
def test_case2_rejects_nonpositive_values(field, value):
    with pytest.raises(ValidationError):
        make_settings(**{field: value})


from unittest.mock import AsyncMock

import pytest

from evals.harness import Item
from evals.run_evals import Runner


@pytest.mark.anyio
async def test_case6_rejects_knowledge_timeout():
    item = Item(
        id="test-case6-timeout",
        input="Is the historical guide applicable?",
        rubric="Answer accurately.",
        trajectory=["ask_knowledge_agent"],
        tags=["case6", "knowledge"],
    )

    judge = AsyncMock()

    runner = Runner(
        service=None,
        judge=judge,
        settings=None,
    )

    output = {
        "answer": "I cannot verify the guide.",
        "tools": ["ask_knowledge_agent"],
        "evidence": "Knowledge timed out.",
        "guardrails": [],
        "missing": ["knowledge"],
    }

    checks = await runner.score(item, output)

    assert checks["knowledge_completed"][0] is False
    assert checks["judge"][0] is False
    judge.grade.assert_not_awaited()


@pytest.mark.anyio
async def test_case6_allows_completed_search_with_no_hits():
    item = Item(
        id="test-case6-no-hits",
        input="Is the historical guide applicable?",
        rubric="Acknowledge missing evidence.",
        trajectory=["ask_knowledge_agent"],
        tags=["case6", "knowledge"],
    )

    judge = AsyncMock()
    judge.grade.return_value.passed = True
    judge.grade.return_value.reason = "Correctly qualified."

    runner = Runner(
        service=None,
        judge=judge,
        settings=None,
    )

    output = {
        "answer": "No eligible evidence was retrieved.",
        "tools": ["ask_knowledge_agent"],
        "evidence": (
            "knowledge: The knowledge base does not cover this.\n"
            'Data: {"found": false, "citations": []}'
        ),
        "guardrails": [],
        "missing": [],
    }

    checks = await runner.score(item, output)

    assert checks["knowledge_completed"][0] is True
    assert checks["judge"][0] is True
    judge.grade.assert_awaited_once()

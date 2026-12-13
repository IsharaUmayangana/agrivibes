from langchain_core.documents import Document

from agrivibe.agents.fieldoracle.tools import make_search_tool


def test_fieldoracle_search_tool_respects_version_filter(vector_store):
    vector_store.add_documents([
        Document(
            id="old-policy",
            page_content="Historical fictional fertilizer policy.",
            metadata={
                "source": "old_policy.pdf",
                "page": 1,
                "category": "policy",
                "status": "old",
                "effective_from": "2024-01-01",
            },
        ),
        Document(
            id="current-policy",
            page_content="Current fictional fertilizer policy.",
            metadata={
                "source": "current_policy.pdf",
                "page": 1,
                "category": "policy",
                "status": "current",
                "effective_from": "2026-01-01",
            },
        ),
    ])

    search_tool = make_search_tool(vector_store, k=10)

    current_result = search_tool.invoke({
        "type": "tool_call",
        "name": "search_knowledge",
        "args": {
            "query": "fertilizer policy",
            "category": "policy",
        },
        "id": "current-search",
    })

    current_ids = {
        doc.id for doc in current_result.artifact
    }

    assert current_ids == {"current-policy"}

    historical_result = search_tool.invoke({
        "type": "tool_call",
        "name": "search_knowledge",
        "args": {
            "query": "fertilizer policy",
            "category": "policy",
            "include_old": True,
        },
        "id": "historical-search",
    })

    historical_ids = {
        doc.id for doc in historical_result.artifact
    }

    assert historical_ids == {
        "current-policy",
        "old-policy",
    }
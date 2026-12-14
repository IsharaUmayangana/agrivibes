from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agrivibe.agents.fieldoracle import build_fieldoracle_agent
from agrivibe.agents.fieldoracle.prompts import SYSTEM_PROMPT
from tests.fakes import ScriptedChatModel


def temporal_documents(vector_store):
    """Index fictional documents with distinct effective dates."""
    vector_store.add_documents([
        Document(
            id="policy-2024-0",
            page_content="Fictional 2024 fertilizer circular.",
            metadata={
                "doc_id": "policy-2024",
                "source": "policy_2024.pdf",
                "page": 1,
                "category": "policy",
                "status": "old",
                "effective_from": "2024-01-01",
                "effective_from_date": 20240101,
            },
        ),
        Document(
            id="policy-2026-0",
            page_content="Fictional 2026 fertilizer circular.",
            metadata={
                "doc_id": "policy-2026",
                "source": "policy_2026.pdf",
                "page": 1,
                "category": "policy",
                "status": "current",
                "effective_from": "2026-01-01",
                "effective_from_date": 20260101,
            },
        ),
    ])


def search_message(call_id, **args):
    """Create a scripted search_knowledge tool call."""
    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": "search_knowledge",
                "args": args,
                "id": call_id,
            }
        ],
    )


def empty_answer():
    """Finish the scripted run without making factual claims."""
    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": "CitedAnswer",
                "args": {
                    "found": False,
                    "sentences": [],
                },
                "id": "final",
            }
        ],
    )


def test_historical_question_uses_date_filtered_tool_trajectory(
    vector_store,
):
    temporal_documents(vector_store)

    model = ScriptedChatModel(
        replies=[
            search_message(
                "historical-search",
                query="fertilizer policy",
                category="policy",
                include_old=True,
                as_of="2024-12-31",
            ),
            empty_answer(),
        ]
    )

    agent = build_fieldoracle_agent(
        model,
        vector_store,
        k=10,
    )

    result = agent.invoke({
        "messages": [
            HumanMessage(
                content="What was the fertilizer policy in 2024?"
            )
        ]
    })

    searches = [
        call
        for message in result["messages"]
        if isinstance(message, AIMessage)
        for call in message.tool_calls
        if call["name"] == "search_knowledge"
    ]

    assert len(searches) == 1
    assert searches[0]["args"]["include_old"] is True
    assert searches[0]["args"]["as_of"] == "2024-12-31"

    tool_messages = [
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage)
        and message.name == "search_knowledge"
    ]

    assert len(tool_messages) == 1

    retrieved_ids = {
        doc.id
        for doc in tool_messages[0].artifact
    }

    assert retrieved_ids == {"policy-2024-0"}


def test_comparison_uses_separate_temporal_searches(vector_store):
    temporal_documents(vector_store)

    model = ScriptedChatModel(
        replies=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_knowledge",
                        "args": {
                            "query": "fertilizer policy 2024",
                            "category": "policy",
                            "include_old": True,
                            "as_of": "2024-12-31",
                        },
                        "id": "search-2024",
                    },
                    {
                        "name": "search_knowledge",
                        "args": {
                            "query": "current fertilizer policy",
                            "category": "policy",
                            "include_old": False,
                        },
                        "id": "search-current",
                    },
                ],
            ),
            empty_answer(),
        ]
    )

    agent = build_fieldoracle_agent(
        model,
        vector_store,
        k=10,
    )

    result = agent.invoke({
        "messages": [
            HumanMessage(
                content=(
                    "Compare the fertilizer policies "
                    "in 2024 and the current period."
                )
            )
        ]
    })

    tool_messages = {
        message.tool_call_id: message
        for message in result["messages"]
        if isinstance(message, ToolMessage)
        and message.name == "search_knowledge"
    }

    assert set(tool_messages) == {
        "search-2024",
        "search-current",
    }

    assert {
        doc.id
        for doc in tool_messages["search-2024"].artifact
    } == {"policy-2024-0"}

    assert {
        doc.id
        for doc in tool_messages["search-current"].artifact
    } == {"policy-2026-0"}


def test_fieldoracle_prompt_describes_temporal_retrieval():
    assert "include_old=true" in SYSTEM_PROMPT
    assert "as_of" in SYSTEM_PROMPT
    assert "December 31" in SYSTEM_PROMPT
    assert "each period" in SYSTEM_PROMPT
    assert "effective_from" in SYSTEM_PROMPT

    # Existing safety and citation requirements must remain.
    assert "Always call search_knowledge" in SYSTEM_PROMPT
    assert "Never use outside knowledge" in SYSTEM_PROMPT
    assert "Copy each passage id exactly" in SYSTEM_PROMPT
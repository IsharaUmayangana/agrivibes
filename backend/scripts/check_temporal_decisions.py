
"""Evaluate real FieldOracle temporal tool selection with fictional documents."""

import json

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agrivibe.agents.fieldoracle import build_fieldoracle_agent
from agrivibe.core.llm import create_chat_model
from agrivibe.dependencies import get_settings
from tests.fakes import FakeVectorStore


def make_store():
    """Build a deterministic knowledge base without calling Pinecone."""
    store = FakeVectorStore()
    store.add_documents([
        Document(
            id="policy-2024-0",
            page_content=(
                "FICTIONAL TEST DOCUMENT. A fertilizer support "
                "scheme became effective on 2024-01-01. "
                "Applications were submitted through local offices."
            ),
            metadata={
                "doc_id": "policy-2024",
                "source": "fictional_policy_2024.pdf",
                "page": 1,
                "category": "policy",
                "status": "old",
                "effective_from": "2024-01-01",
                "effective_from_date": 20240101,
            },
        ),
        Document(
            id="policy-2026-0",
            page_content=(
                "FICTIONAL TEST DOCUMENT. A replacement fertilizer "
                "support scheme became effective on 2026-01-01. "
                "Applications use an online portal."
            ),
            metadata={
                "doc_id": "policy-2026",
                "source": "fictional_policy_2026.pdf",
                "page": 1,
                "category": "policy",
                "status": "current",
                "effective_from": "2026-01-01",
                "effective_from_date": 20260101,
            },
        ),
    ])
    return store


def search_calls(messages):
    """Extract search decisions made by the model."""
    return [
        call["args"]
        for message in messages
        if isinstance(message, AIMessage)
        for call in message.tool_calls
        if call["name"] == "search_knowledge"
    ]


def retrieved_ids(messages):
    """Extract actual document IDs returned by the search tool."""
    return {
        doc.id
        for message in messages
        if isinstance(message, ToolMessage)
        and message.name == "search_knowledge"
        for doc in (message.artifact or [])
    }


def evaluate_decision(name, calls, ids):
    """Evaluate tool selection and retrieved-document eligibility."""
    if name == "current":
        return (
            bool(calls)
            and all(
                not call.get("include_old", False)
                and call.get("as_of") is None
                for call in calls
            )
            and ids == {"policy-2026-0"}
        )

    if name == "historical":
        return (
            any(
                call.get("include_old") is True
                and str(call.get("as_of")) == "2024-12-31"
                for call in calls
            )
            and ids == {"policy-2024-0"}
        )

    if name == "comparison":
        has_historical = any(
            call.get("include_old") is True
            and str(call.get("as_of")) == "2024-12-31"
            for call in calls
        )
        has_current = any(
            not call.get("include_old", False)
            and call.get("as_of") is None
            for call in calls
        )
        return (
            has_historical
            and has_current
            and ids == {"policy-2024-0", "policy-2026-0"}
        )

    raise ValueError(f"Unknown scenario: {name}")


def main():
    """Run the real FieldOracle model against three temporal questions."""
    settings = get_settings()
    model = create_chat_model(settings)
    store = make_store()

    scenarios = [
        (
            "current",
            "What is the current fertilizer support policy?",
        ),
        (
            "historical",
            "What was the fertilizer support policy in 2024?",
        ),
        (
            "comparison",
            ("Compare the fertilizer support policy in 2024 "
             "with the current policy."),
        ),
    ]

    results = []

    for name, question in scenarios:
        # New graph each time; no conversation history contamination.
        agent = build_fieldoracle_agent(model, store, k=10)

        print(f"\n{'=' * 65}")
        print(f"SCENARIO: {name}")
        print(f"QUESTION: {question}")

        try:
            result = agent.invoke({
                "messages": [HumanMessage(content=question)]
            })

            calls = search_calls(result["messages"])
            ids = retrieved_ids(result["messages"])
            passed = evaluate_decision(name, calls, ids)

            print("SEARCH TOOL ARGUMENTS:")
            print(json.dumps(calls, indent=2, default=str))

            print("RETRIEVED DOCUMENT IDS:", sorted(ids))
            print("STRUCTURED ANSWER:", result.get("structured_response"))
            print("DECISION CHECK:", "PASS" if passed else "FAIL")

            results.append((name, passed))

        except Exception as error: # noqa: BLE001
            # An evaluation failure must not prevent the remaining scenarios
            print(f"ERROR: {type(error).__name__}: {error}")
            results.append((name, False))

    print(f"\n{'=' * 65}")
    print("SUMMARY")
    for name, passed in results:
        print(f"{name}: {'PASS' if passed else 'FAIL'}")

    print(f"Passed: {sum(ok for _, ok in results)}/{len(results)}")


if __name__ == "__main__":
    main()

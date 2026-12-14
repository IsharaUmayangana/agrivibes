from langchain_core.documents import Document
from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage

from agrivibe.agents.fieldoracle import CitedSentence


def current_turn(messages: list[BaseMessage]) -> list[BaseMessage]:
    """Drops the earlier turns of a thread, keeping the latest question onwards.

    Args:
        messages: The thread's full message history after a run.

    Returns:
        The messages from the last user message to the end.
    """
    starts = [i for i, message in enumerate(messages) if isinstance(message, HumanMessage)]
    return messages[starts[-1]:] if starts else messages


def retrieved_chunks(messages: list[BaseMessage]) -> dict[str, Document]:
    """Collects every chunk the search tool returned during one agent run.

    Args:
        messages: The agent's message history for the run.

    Returns:
        The retrieved chunks, keyed by record id (`<doc_id>-<n>`). Metadata
        chunk_id is only the chunk's position and repeats across documents.
    """
    chunks = {}
    for message in messages:
        if isinstance(message, ToolMessage) and message.name == "search_knowledge":
            for doc in message.artifact or []:
                chunks[doc.id] = doc
    return chunks


def validate_citations(
    sentences: list[CitedSentence],
    chunks: dict[str, Document],
) -> list[CitedSentence] | None:
    """Normalize citation brackets and reject unsupported references."""
    validated = []

    for item in sentences:
        if not item.sentence.strip() or not item.citations:
            return None

        citations = []

        for citation in item.citations:
            # Exact IDs take priority.
            if citation in chunks:
                canonical = citation

            # Accept the bracket format observed in live evaluation.
            elif (
                citation.startswith("[")
                and citation.endswith("]")
                and citation[1:-1] in chunks
            ):
                canonical = citation[1:-1]

            else:
                return None

            if canonical not in citations:
                citations.append(canonical)

        validated.append(
            item.model_copy(update={"citations": citations})
        )

    return validated
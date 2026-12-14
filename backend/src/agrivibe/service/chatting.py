import re
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, BaseMessage

from agrivibe.agents.orchestrator.memory import FarmerContext
from agrivibe.core.guardrails import start_recording
from agrivibe.core.tracing import Observability, run_config
from agrivibe.models.chat import ChatResponse
from agrivibe.service.answering import current_turn


def tools_called(messages: list[BaseMessage]) -> list[str]:
    """Lists the tools the orchestrator called, in order.

    Args:
        messages: The orchestrator's messages for one turn.

    Returns:
        The tool names. A specialist's own tool calls are not here: they stay inside
        the specialist's run.
    """
    return [call["name"] for message in messages if isinstance(message, AIMessage) for call in message.tool_calls]


def preserve_knowledge_citations(
    answer: str,
    findings: dict,
) -> str:
    """Use verified knowledge text if final citation IDs were changed."""
    if set(findings) != {"knowledge"}:
        return answer

    finding = findings["knowledge"]
    data = finding.get("data") or {}

    if not data.get("found") or finding.get("status"):
        return answer

    expected = set(data.get("citations") or [])
    if not expected:
        return answer

    actual = {
        citation.strip()
        for bracket in re.findall(r"\[([^\[\]]+)\]", answer)
        for citation in bracket.split(",")
    }

    if actual != expected:
        return finding["summary"]

    return answer


class ChatService:
    """Runs the farmer's messages through the orchestrator."""

    def __init__(
        self,
        orchestrator,
        tracer: BaseCallbackHandler | None = None,
        observability: Observability | None = None,
        tags: list[str] | None = None,
    ):
        """Initializes the service.

        Args:
            orchestrator: The agent built by `build_orchestrator`.
            tracer: A callback handler to trace with, or None. Tests pass a recording one.
            observability: Langfuse, one trace per turn with a known id (Lesson 3). Takes precedence over `tracer`.
            tags: Tags for every trace, for example ["guardrails:on"].
        """
        self.orchestrator = orchestrator
        self.tracer = tracer
        self.observability = observability
        self.tags = tags or []

    async def chat(self, message: str, user_id: str, thread_id: str | None = None) -> ChatResponse:
        """Sends one message to the orchestrator and returns its reply.

        Args:
            message: What the farmer wrote.
            user_id: Who wrote it. Keys the farmer's long-term memory.
            thread_id: The conversation to continue. A new one is started when empty.

        Returns:
            The reply, the tools the orchestrator called for it, and the saved requirements
            and findings.
        """
        thread_id = thread_id or str(uuid4())
        trace_id, tracer = None, self.tracer
        if self.observability is not None:
            trace_id, tracer = self.observability.new_trace()
        events = start_recording()  # guardrails and tool errors append here during the run
        result = await self.orchestrator.ainvoke(
            # The empty findings clear the last question's evidence (see merge_findings).
            {"messages": [{"role": "user", "content": message}], "findings": {}},
            run_config("chat", thread_id, tracer, user_id, self.tags),
            context=FarmerContext(user_id=user_id),
        )
        if self.observability is not None and trace_id is not None:
            self.observability.record_events(trace_id, events)

        findings = result.get("findings") or {}

        missing = [
            name
            for name, finding in findings.items()
            if finding.get("status") in {"failed", "timeout"}
        ]

        answer = preserve_knowledge_citations(
            result["messages"][-1].text,
            findings,
        )

        if missing:
            unavailable = ", ".join(
                name.replace("_", " ").title()
                for name in missing
            )
            answer += (
                f"\n\nNote: Information from the following "
                f"specialist(s) was unavailable: {unavailable}. "
                "The answer may be incomplete."
            )

        return ChatResponse(
            message=message,
            user_id=user_id,
            thread_id=thread_id,
            answer=answer,
            tools_called=tools_called(current_turn(result["messages"])),
            requirements=result.get("requirements"),
            findings=findings,
            missing=missing,
            trace_id=trace_id,
            guardrails=sorted({name for name, _ in events}),
        )

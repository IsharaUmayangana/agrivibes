"""What the Weather and Farm Context agents share: the field they work on, and the report they return.

The model never decides which field it reads, and never copies a number. The field comes
from the runtime context, and the numbers come from FieldSat's own reply. The model only
writes the summary.
"""

from dataclasses import dataclass
from typing import Any, Literal, cast

from langchain.agents.middleware import AgentMiddleware, AgentState
from langchain_core.messages import ToolMessage
from langgraph.runtime import Runtime
from pydantic import BaseModel

from agrivibe.core.tool_cache import ToolResultCache


@dataclass
class FieldContext:
    """The field to report on. Pass it with every run: `ainvoke(..., context=FieldContext(field_id))`."""

    field_id: str


class FieldReport(BaseModel):
    """A specialist's answer, found under `structured_response`."""

    field_id: str  # from the context
    summary: str  # the agent's last message, in its own words
    data: dict[str, Any] | None  # FieldSat's reply, exactly as the server sent it. None if the tool failed.
    status: Literal["failed"] | None = None  # "failed" if the tool failed, None if it succeeded


class FieldSatReport(AgentMiddleware[AgentState, FieldContext]):
    """Pins every FieldSat call to the context's field, then builds the FieldReport."""

    def __init__(self, cache: ToolResultCache | None = None):
        super().__init__()
        self.cache = cache

    async def awrap_tool_call(self, request, handler):
        """Runs the tool on the context's field, whatever field_id the model wrote."""

        context = cast(FieldContext, request.runtime.context)  # the type checker cannot see it from here

        # Never trust a field_id supplied by the model.
        args = {
            **request.tool_call["args"],
            "field_id": context.field_id
        }

        overridden_request = request.override(
            tool_call={
                **request.tool_call,
                "args": args,
            }
        )

        # No cache configured: preserve original behavior.
        if self.cache is None:
            return await handler(overridden_request)

        return await self.cache.get_or_call(
            tool_name=request.tool_call["name"],
            args=args,
            call=lambda: handler(overridden_request),
            tool_call_id=request.tool_call["id"]
        )

    def after_agent(self, state: AgentState, runtime: Runtime[FieldContext]) -> dict:
        """Builds the FieldReport once the agent has finished and preserve underlying tool failures."""

        tool_replies = [
            message
            for message in state["messages"]
            if isinstance(message, ToolMessage)
        ]

        # A tool can fail even when the specialist agent itself
        # successfully generates its final explanation.
        tool_failed = any(
            message.status == "error"
            for message in tool_replies
        )

        successful_replies = [
            message
            for message in tool_replies
            if (
                message.status == "success"
                and isinstance(message.artifact, dict)
                and message.artifact.get("structured_content") is not None
            )
        ]

        # Never use evidence from an earlier successful call
        # to conceal a later tool failure.
        data = (
            successful_replies[-1].artifact["structured_content"]
            if successful_replies and not tool_failed
            else None
        )

        report = FieldReport(
            field_id=runtime.context.field_id,
            summary=state["messages"][-1].text,
            data=data,
            status="failed" if tool_failed else None
        )
        return {"structured_response": report}

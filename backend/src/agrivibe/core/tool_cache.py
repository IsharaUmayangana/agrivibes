
"""An in-memory TTL cache for successful read-only tool results."""

import json
import time
from collections.abc import Awaitable, Callable
from copy import deepcopy
from typing import Any

from langchain_core.messages import ToolMessage


class ToolResultCache:
    """Caches successful tool results by tool name and arguments."""

    READ_ONLY_TOOLS = frozenset({
        "list_fields",
        "get_weather_context",
        "get_satellite_analysis",
    })

    def __init__(
        self,
        ttl_s: float,
        clock: Callable[[], float] = time.monotonic,
    ):
        if ttl_s <= 0:
            raise ValueError("Cache TTL must be greater than zero")

        self.ttl_s = ttl_s
        self.clock = clock
        self._entries: dict[str, tuple[float, ToolMessage]] = {}

    @staticmethod
    def make_key(tool_name: str, args: dict[str, Any]) -> str:
        """Use all arguments, regardless of their insertion order."""
        return json.dumps(
            {"tool": tool_name, "args": args},
            sort_keys=True,
            separators=(",", ":"),
        )

    async def get_or_call(
        self,
        tool_name: str,
        args: dict[str, Any],
        call: Callable[[], Awaitable[ToolMessage]],
        tool_call_id: str | None = None,
    ) -> ToolMessage:
        """Reuse a valid result, otherwise execute the actual tool."""
        if tool_name not in self.READ_ONLY_TOOLS:
            return await call()

        key = self.make_key(tool_name, args)
        entry = self._entries.get(key)

        if entry is not None:
            expires_at, cached_result = entry

            if self.clock() < expires_at:
                result = deepcopy(cached_result)

                if tool_call_id is not None:
                    result = result.model_copy(
                        update={"tool_call_id": tool_call_id}
                    )

                return result

            del self._entries[key]

        result = await call()

        # Never cache errors, exceptions, or results without structured data.
        if (
            isinstance(result, ToolMessage)
            and result.status == "success"
            and isinstance(result.artifact, dict)
            and result.artifact.get("structured_content") is not None
        ):
            self._entries[key] = (
                self.clock() + self.ttl_s,
                deepcopy(result),
            )

        return result

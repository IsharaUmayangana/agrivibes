
import asyncio

from langchain_core.messages import ToolMessage

from agrivibe.core.tool_cache import ToolResultCache


def test_cache_hit_and_expiry():
    now = [0.0]
    cache = ToolResultCache(ttl_s=60, clock=lambda: now[0])
    calls = [0]

    async def fetch():
        calls[0] += 1
        return ToolMessage(
            content="Weather data",
            tool_call_id=str(calls[0]),
            artifact={"structured_content": {"rain_mm": 10}},
        )

    async def scenario():
        args = {"field_id": "A"}

        first = await cache.get_or_call(
            "get_weather_context", args, fetch
        )
        second = await cache.get_or_call(
            "get_weather_context", args, fetch
        )

        assert calls[0] == 1
        assert first.artifact == second.artifact

        now[0] = 61

        await cache.get_or_call(
            "get_weather_context", args, fetch
        )
        assert calls[0] == 2

    asyncio.run(scenario())


def test_different_fields_do_not_share_cache():
    cache = ToolResultCache(ttl_s=60)
    calls = [0]

    async def fetch():
        calls[0] += 1
        return ToolMessage(
            content="Data",
            tool_call_id="1",
            artifact={"structured_content": {"ok": True}},
        )

    async def scenario():
        await cache.get_or_call(
            "get_weather_context", {"field_id": "A"}, fetch
        )
        await cache.get_or_call(
            "get_weather_context", {"field_id": "B"}, fetch
        )
        assert calls[0] == 2

    asyncio.run(scenario())


def test_failures_are_not_cached():
    cache = ToolResultCache(ttl_s=60)
    calls = [0]

    async def fetch():
        calls[0] += 1
        return ToolMessage(
            content="Service unavailable",
            tool_call_id="1",
            status="error",
        )

    async def scenario():
        args = {"field_id": "A"}

        await cache.get_or_call(
            "get_weather_context", args, fetch
        )
        await cache.get_or_call(
            "get_weather_context", args, fetch
        )

        assert calls[0] == 2

    asyncio.run(scenario())


def test_uncacheable_tools_always_execute():
    cache = ToolResultCache(ttl_s=60)
    calls = [0]

    async def fetch():
        calls[0] += 1
        return ToolMessage(
            content="OK",
            tool_call_id="1",
            artifact={"structured_content": {"ok": True}},
        )

    async def scenario():
        for _ in range(2):
            await cache.get_or_call(
                "update_farm_record", {"field_id": "A"}, fetch
            )
        assert calls[0] == 2

    asyncio.run(scenario())


def test_cache_hit_uses_current_tool_call_id():
    cache = ToolResultCache(ttl_s=60)
    calls = [0]

    async def fetch():
        calls[0] += 1
        return ToolMessage(
            content="Weather",
            tool_call_id="call_001",
            artifact={"structured_content": {"rain_mm": 10}},
        )

    async def scenario():
        first = await cache.get_or_call(
            "get_weather_context",
            {"field_id": "A"},
            fetch,
            tool_call_id="call_001",
        )

        second = await cache.get_or_call(
            "get_weather_context",
            {"field_id": "A"},
            fetch,
            tool_call_id="call_002",
        )

        assert calls[0] == 1
        assert first.tool_call_id == "call_001"
        assert second.tool_call_id == "call_002"
        assert first.artifact == second.artifact

    asyncio.run(scenario())
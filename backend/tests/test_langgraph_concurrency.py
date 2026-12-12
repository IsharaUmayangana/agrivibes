
import asyncio
import re

import httpx
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from pydantic import Field

from agrivibe.agents.orchestrator import build_orchestrator
from agrivibe.agents.weather import build_weather_agent
from agrivibe.dependencies import get_chat_service
from agrivibe.main import app
from agrivibe.service.chatting import ChatService
from tests.fakes import load_fake_fieldsat


FIELD_PATTERN = re.compile(r"SL-PADDY-TEST-\d{2}")


class ConcurrentRoutingModel(BaseChatModel):
    """Stateless fake LLM that routes from conversation history."""

    role: str
    active: int = 0
    max_active: int = 0

    @property
    def _llm_type(self) -> str:
        return "concurrent-routing-fake"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(
        self,
        messages,
        stop=None,
        run_manager=None,
        **kwargs,
    ):
        # Find the field from the latest human message.
        humans = [
            message.text
            for message in messages
            if isinstance(message, HumanMessage)
        ]

        field_id = FIELD_PATTERN.search(humans[-1]).group()

        if self.role == "weather":
            has_tool_reply = any(
                isinstance(message, ToolMessage)
                for message in messages
            )

            if not has_tool_reply:
                reply = AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "get_weather_context",
                        "args": {"field_id": "UNTRUSTED-FIELD"},
                        "id": f"weather-{field_id}",
                    }],
                )
            else:
                reply = AIMessage(
                    content=f"Weather checked for {field_id}."
                )

        else:
            previous_tools = [
                call["name"]
                for message in messages
                if isinstance(message, AIMessage)
                for call in message.tool_calls
            ]

            if "save_requirements" not in previous_tools:
                reply = AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "save_requirements",
                        "args": {
                            "field_id": field_id,
                            "crop": "paddy",
                            "problem": "Check weather",
                            "timeframe": "now",
                        },
                        "id": f"save-{field_id}",
                    }],
                )

            elif "ask_weather_agent" not in previous_tools:
                reply = AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "ask_weather_agent",
                        "args": {
                            "task": "Check recent rainfall",
                        },
                        "id": f"specialist-{field_id}",
                    }],
                )

            else:
                reply = AIMessage(
                    content=f"Completed weather check for {field_id}."
                )

        return ChatResult(
            generations=[ChatGeneration(message=reply)]
        )

    async def _agenerate(
        self,
        messages,
        stop=None,
        run_manager=None,
        **kwargs,
    ):
        self.active += 1
        self.max_active = max(self.max_active, self.active)

        try:
            await asyncio.sleep(0.02)
            return self._generate(
                messages,
                stop=stop,
                run_manager=run_manager,
                **kwargs,
            )
        finally:
            self.active -= 1


def test_ten_concurrent_real_langgraph_chats():
    async def scenario():
        fieldsat = await load_fake_fieldsat()

        orchestrator_model = ConcurrentRoutingModel(
            role="orchestrator"
        )
        weather_model = ConcurrentRoutingModel(role="weather")

        weather_agent = build_weather_agent(
            weather_model,
            fieldsat,
        )

        # One shared real LangGraph instance and memory store.
        graph = build_orchestrator(
            orchestrator_model,
            fieldsat,
            weather_agent,
            None,
            None,
            None,
            checkpointer=InMemorySaver(),
            store=InMemoryStore(),
            specialist_timeout_s=2.0,
        )

        app.dependency_overrides[get_chat_service] = (
            lambda: ChatService(graph)
        )

        transport = httpx.ASGITransport(app=app)

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:

            async def send(index):
                field_id = f"SL-PADDY-TEST-{index:02d}"

                response = await client.post(
                    "/chat",
                    json={
                        "message": f"Check weather for {field_id}",
                        "user_id": f"farmer-{index:02d}",
                    },
                )

                return index, response

            results = await asyncio.gather(
                *(send(i) for i in range(10))
            )

        thread_ids = set()

        for index, response in results:
            assert response.status_code == 200, response.text

            body = response.json()
            field_id = f"SL-PADDY-TEST-{index:02d}"

            assert body["user_id"] == f"farmer-{index:02d}"
            assert body["requirements"]["field_id"] == field_id

            assert body["missing"] == []

            assert (
                body["findings"]["weather"]["summary"]
                == f"Weather checked for {field_id}."
            )

            assert body["answer"] == (
                f"Completed weather check for {field_id}."
            )

            assert body["tools_called"] == [
                "save_requirements",
                "ask_weather_agent",
            ]

            thread_ids.add(body["thread_id"])

        assert len(thread_ids) == 10

        # Prove that actual model calls overlapped.
        assert orchestrator_model.max_active > 1

    try:
        asyncio.run(scenario())
    finally:
        app.dependency_overrides.pop(get_chat_service, None)

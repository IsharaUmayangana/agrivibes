
import asyncio

import httpx
from langchain_core.messages import AIMessage, HumanMessage

from agrivibe.dependencies import get_chat_service
from agrivibe.main import app
from agrivibe.service.chatting import ChatService


class ConcurrentFakeOrchestrator:
    """Simulates overlapping orchestrator runs."""

    def __init__(self):
        self.active = 0
        self.max_active = 0

    async def ainvoke(self, inputs, config, context):
        self.active += 1
        self.max_active = max(self.max_active, self.active)

        try:
            # Simulate asynchronous agent processing.
            await asyncio.sleep(0.05)

            user_id = context.user_id
            thread_id = config["configurable"]["thread_id"]

            message = inputs["messages"][-1]["content"]

            return {
                "messages": [
                    HumanMessage(content=message),
                    AIMessage(
                        content=(
                            f"Response for {user_id} "
                            f"in thread {thread_id}"
                        )
                    ),
                ],
                "requirements": {
                    "field_id": f"FIELD-{user_id}",
                    "crop": "paddy",
                    "problem": "Check field",
                    "timeframe": "now",
                },
                "findings": {
                    "weather": {
                        "summary": f"Weather for {user_id}",
                        "data": {
                            "field_id": f"FIELD-{user_id}"
                        },
                    }
                },
            }

        finally:
            self.active -= 1


def test_ten_concurrent_chat_requests_are_isolated():
    orchestrator = ConcurrentFakeOrchestrator()
    service = ChatService(orchestrator)

    app.dependency_overrides[get_chat_service] = lambda: service

    async def scenario():
        transport = httpx.ASGITransport(app=app)

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:

            async def send_request(index):
                return await client.post(
                    "/chat",
                    json={
                        "message": f"Check field {index}",
                        "user_id": f"farmer-{index:02d}",
                    },
                )

            responses = await asyncio.gather(
                *(send_request(i) for i in range(10))
            )

            assert all(
                response.status_code == 200
                for response in responses
            )

            thread_ids = set()

            for index, response in enumerate(responses):
                body = response.json()
                expected_user = f"farmer-{index:02d}"
                expected_field = f"FIELD-{expected_user}"

                assert body["user_id"] == expected_user
                assert body["message"] == f"Check field {index}"

                assert expected_user in body["answer"]
                assert body["thread_id"] in body["answer"]

                assert (
                    body["requirements"]["field_id"]
                    == expected_field
                )

                assert (
                    body["findings"]["weather"]["data"]["field_id"]
                    == expected_field
                )

                assert body["missing"] == []

                thread_ids.add(body["thread_id"])

            # Every new conversation has its own thread.
            assert len(thread_ids) == 10

            # Proves the requests actually overlapped.
            assert orchestrator.max_active > 1

    try:
        asyncio.run(scenario())
    finally:
        app.dependency_overrides.pop(get_chat_service, None)
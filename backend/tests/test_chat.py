import asyncio

from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from agrivibe.agents.advisory import build_advisory_agent
from agrivibe.agents.farm_context import build_farm_context_agent
from agrivibe.agents.fieldoracle import build_fieldoracle_agent
from agrivibe.agents.orchestrator import build_orchestrator
from agrivibe.agents.weather import build_weather_agent
from agrivibe.core.guardrails import advisory_guardrails, orchestrator_guardrails, specialist_guardrails
from agrivibe.dependencies import get_chat_service
from agrivibe.main import app
from agrivibe.service.chatting import ChatService
from tests.conftest import upload
from tests.fakes import ScriptedChatModel, load_fake_fieldsat

MINNERIYA = "SL-PADDY-MINNERIYA"
REQUIREMENTS = {"field_id": MINNERIYA, "crop": "paddy", "problem": "is the field stressed", "timeframe": "now"}

def calls(*tool_calls):
    """One model turn that calls one or more tools. Several calls run in parallel."""
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": f"{name}-{i}"} for i, (name, args) in enumerate(tool_calls)],
    )


def use_orchestrator(vector_store, settings=None, moderate=None, specialist_timeout_s=8.0, **replies):
    """Builds the real agents, each with a scripted model, and puts them behind POST /chat.

    Pass `settings` to add the guardrails those settings ask for (Lesson 3), and `moderate`
    to stand in for the moderation model.

    Returns the orchestrator and the scripted models by name, so a test can read what
    each model was sent.
    """
    names = ["orchestrator", "weather", "farm_context", "knowledge", "advisory"]
    models = {name: ScriptedChatModel(replies=list(replies.get(name, []))) for name in names}
    fieldsat = asyncio.run(load_fake_fieldsat())
    specialist_guards = specialist_guardrails(settings) if settings else []
    agent = build_orchestrator(
        models["orchestrator"],
        fieldsat,
        build_weather_agent(models["weather"], fieldsat, specialist_guards),
        build_farm_context_agent(models["farm_context"], fieldsat, specialist_guards),
        build_fieldoracle_agent(models["knowledge"], vector_store),
        build_advisory_agent(models["advisory"], advisory_guardrails(settings) if settings else []),
        checkpointer=InMemorySaver(),
        store=InMemoryStore(),
        guardrails=orchestrator_guardrails(settings, moderate) if settings else [],
        specialist_timeout_s=specialist_timeout_s,
    )
    service = ChatService(agent)
    app.dependency_overrides[get_chat_service] = lambda: service
    return agent, models


def chat(client, message, user_id="farmer-001", thread_id=None):
    return client.post("/chat", json={"message": message, "user_id": user_id, "thread_id": thread_id}).json()


FIELD_STATE = {
    "orchestrator": [
        calls(("save_requirements", REQUIREMENTS)),
        calls(("ask_farm_context_agent", {"task": "NDVI trend over 14 days"}),
              ("ask_weather_agent", {"task": "Rain last week and next 48 hours"})),
        AIMessage(content="Your field got less green in the last two weeks, and more heavy rain is coming."),
    ],
    "farm_context": [
        calls(("get_satellite_analysis", {"field_id": MINNERIYA, "comparison_days": 14})),
        AIMessage(content="NDVI fell 15.2% in 14 days."),
    ],
    "weather": [
        calls(("get_weather_context", {"field_id": MINNERIYA})),
        AIMessage(content="46 mm of rain expected in 48 hours."),
    ],
}


def test_field_state_question_calls_two_specialists_in_parallel(client, vector_store):
    use_orchestrator(vector_store, **FIELD_STATE)

    body = chat(client, "Is my Minneriya field stressed?")

    assert body["tools_called"] == ["save_requirements", "ask_farm_context_agent", "ask_weather_agent"]
    assert body["answer"].startswith("Your field got less green")
    assert body["missing"] == []


def test_knowledge_question_returns_fieldoracle_citations(client, vector_store):
    upload(client, "fertiliser_subsidy_circular_2026.pdf", "policy")
    first = next(iter(vector_store.store))
    use_orchestrator(
        vector_store,
        orchestrator=[
            calls(("ask_knowledge_agent", {"question": "When do fertiliser subsidy claims close?"})),
            AIMessage(content=f"Claims close on 15 November 2026. [{first}]"),
        ],
        knowledge=[
            calls(("search_knowledge", {"query": "subsidy claim deadline", "category": "policy"})),
            calls(("CitedAnswer", {"found": True, "sentences": [
                {"sentence": "Claims close on 15 November 2026.", "citations": [first]},
            ]})),
        ],
    )

    body = chat(client, "When do subsidy claims close?")

    assert body["tools_called"] == ["ask_knowledge_agent"]
    assert body["findings"] == {
        "knowledge": {
            "summary": f"Claims close on 15 November 2026. [{first}]",
            "data": {"found": True, "citations": [first]},
        }
    }


def test_a_failing_specialist_does_not_end_the_chat(client, vector_store):
    use_orchestrator(
        vector_store,
        orchestrator=[
            calls(("save_requirements", REQUIREMENTS)),
            calls(("ask_weather_agent", {"task": "Rain last week"})),
            AIMessage(content="The weather data is unavailable right now."),
        ],
        weather=[],  # the scripted model has no replies, so the Weather Agent raises
    )

    body = chat(client, "Has it rained on my Minneriya field?")

    assert body["answer"].startswith("The weather data is unavailable right now.")
    assert "Weather" in body["answer"]
    assert body["findings"]["weather"]["summary"].startswith("This agent failed")
    assert body["findings"]["weather"]["data"] == {}
    assert body["missing"] == ["weather"]


def test_follow_up_keeps_the_conversation(client, vector_store):
    agent, _ = use_orchestrator(
        vector_store,
        orchestrator=[
            calls(("list_fields", {})),
            AIMessage(content="Which field? Minneriya Paddy Fields is the one I know."),
            AIMessage(content="Thanks, I will use SL-PADDY-MINNERIYA."),
        ],
    )

    first = chat(client, "Is my field stressed?")
    second = chat(client, "Minneriya", thread_id=first["thread_id"])

    assert first["tools_called"] == ["list_fields"]
    assert second["tools_called"] == []
    messages = agent.get_state({"configurable": {"thread_id": first["thread_id"]}}).values["messages"]
    assert [m.text for m in messages if m.type == "human"] == ["Is my field stressed?", "Minneriya"]


def test_a_specialist_needs_a_saved_field(client, vector_store):
    _, models = use_orchestrator(
        vector_store,
        orchestrator=[
            calls(("ask_weather_agent", {"task": "Rain last week"})),
            AIMessage(content="Which field do you mean?"),
        ],
    )

    body = chat(client, "Has it rained?")

    # The field comes from the saved requirements, so without one the specialist never runs.
    assert body["findings"]["weather"]["summary"].startswith("No field is saved yet")
    assert models["weather"].calls == 0


# Central memory


def test_specialists_read_the_requirements_and_write_findings(client, vector_store):
    _, models = use_orchestrator(vector_store, **FIELD_STATE)

    body = chat(client, "Is my Minneriya field stressed?")

    assert body["requirements"] == REQUIREMENTS
    # Each finding is the specialist's summary, plus FieldSat's reply as data.
    assert body["findings"]["weather"]["summary"] == "46 mm of rain expected in 48 hours."
    assert body["findings"]["weather"]["data"]["rainfall_last_7_days_mm"] == 112.0
    assert body["findings"]["farm_context"]["summary"] == "NDVI fell 15.2% in 14 days."
    assert body["findings"]["farm_context"]["data"]["field_id"] == MINNERIYA
    # The Weather Agent saw the saved requirements above the task, not the farmer's chat.
    task = models["weather"].received[0][-1].text
    assert task.startswith(f"Field: {MINNERIYA} (paddy)")
    assert task.endswith("Rain last week and next 48 hours")


def test_a_new_message_clears_findings_but_keeps_requirements(client, vector_store):
    replies = dict(FIELD_STATE)
    replies["orchestrator"] = FIELD_STATE["orchestrator"] + [
        calls(("ask_knowledge_agent", {"question": "When is the first top dressing due?"})),
        AIMessage(content="The knowledge base does not say."),
    ]
    replies["knowledge"] = [
        calls(("search_knowledge", {"query": "first top dressing"})),
        calls(("CitedAnswer", {"found": False, "sentences": []})),
    ]
    use_orchestrator(vector_store, **replies)

    first = chat(client, "Is my Minneriya field stressed?")
    second = chat(client, "When is the first top dressing due?", thread_id=first["thread_id"])

    assert second["findings"] == {
        "knowledge": {"summary": "The knowledge base does not cover this.", "data": {"found": False, "citations": []}}
    }
    assert second["requirements"] == REQUIREMENTS
    assert second["missing"] == []


def test_the_farm_is_remembered_in_a_new_conversation(client, vector_store):
    replies = dict(FIELD_STATE)
    replies["orchestrator"] = FIELD_STATE["orchestrator"] + [
        AIMessage(content="Hello again."),
        AIMessage(content="Hello."),
    ]
    _, models = use_orchestrator(vector_store, **replies)

    chat(client, "Is my Minneriya field stressed?", user_id="farmer-001")
    chat(client, "Hi", user_id="farmer-001")  # a new thread, same farmer
    chat(client, "Hi", user_id="farmer-002")  # a new thread, another farmer

    same_farmer = models["orchestrator"].received[-2][0].text  # the system prompt of each call
    other_farmer = models["orchestrator"].received[-1][0].text
    assert f"This farmer's saved field is {MINNERIYA} (paddy)" in same_farmer
    assert "This farmer's saved field" not in other_farmer


# The Advisory Agent


def test_a_decision_ends_with_the_advisory_agent(client, vector_store):
    upload(client, "paddy_cultivation_guide.pdf", "cultivation_guide")
    passage = next(iter(vector_store.store))
    _, models = use_orchestrator(
        vector_store,
        orchestrator=[
            calls(("save_requirements", {**REQUIREMENTS, "problem": "spray fungicide", "timeframe": "this week"})),
            calls(("ask_farm_context_agent", {"task": "NDVI trend over 14 days"}),
                  ("ask_weather_agent", {"task": "Rain last week and next 48 hours"}),
                  ("ask_knowledge_agent", {"question": "When should paddy be sprayed?"})),
            calls(("ask_advisory_agent", {"decision": "Should the farmer spray fungicide this week?"})),
        ],
        farm_context=FIELD_STATE["farm_context"],
        weather=FIELD_STATE["weather"],
        knowledge=[
            calls(("search_knowledge", {"query": "spraying paddy rain"})),
            calls(("CitedAnswer", {"found": True, "sentences": [
                {"sentence": "Do not spray before rain.", "citations": [passage]},
            ]})),
        ],
        advisory=[AIMessage(content=f"Wait. Heavy rain is expected (weather) and spray washes off [{passage}].")],
    )

    body = chat(client, "Should I spray my Minneriya field this week?")

    assert body["tools_called"][-1] == "ask_advisory_agent"
    # return_direct: the Advisory Agent's answer is the reply, with no extra orchestrator turn.
    assert body["answer"] == f"Wait. Heavy rain is expected (weather) and spray washes off [{passage}]."
    assert models["orchestrator"].calls == 3
    # The Advisory Agent was sent the decision and all three findings from central memory.
    sent = models["advisory"].received[0][-1].text
    assert "Decision to make: Should the farmer spray fungicide this week?" in sent
    # Each finding arrives as its summary, then its data as JSON.
    assert "farm_context:\nNDVI fell 15.2% in 14 days.\nData: {" in sent
    assert '"ndvi_change_percentage": -15.2' in sent
    assert "weather:\n46 mm of rain expected in 48 hours.\nData: {" in sent
    assert '"heavy_rain_expected": true' in sent
    assert f"knowledge:\nDo not spray before rain. [{passage}]" in sent
    assert body["missing"] == []
    assert "advisory" not in body["findings"]


def test_slow_weather_specialist_times_out(
    client,
    vector_store,
    monkeypatch,
):
    class SlowWeatherAgent:
        name = "slow_weather_agent"

        async def ainvoke(self, *args, **kwargs):
            await asyncio.sleep(0.2)
            raise AssertionError(
                "The specialist should have timed out"
            )

    monkeypatch.setattr(
        "tests.test_chat.build_weather_agent",
        lambda *args, **kwargs: SlowWeatherAgent(),
    )

    use_orchestrator(
        vector_store,
        specialist_timeout_s=0.02,
        orchestrator=[
            calls(("save_requirements", REQUIREMENTS)),
            calls((
                "ask_weather_agent",
                {"task": "Rain last week"},
            )),
            AIMessage(
                content=(
                    "Weather information is unavailable "
                    "because the specialist timed out."
                )
            ),
        ],
    )

    body = chat(
        client,
        "How much rain fell on my Minneriya field?",
    )

    assert "timed out" in body["findings"]["weather"]["summary"]
    assert body["findings"]["weather"]["data"] == {}
    assert "unavailable" in body["answer"]
    assert body["missing"] == ["weather"]


def test_slow_satellite_tool_times_out_farm_context(
    client, vector_store
):
    slow_requirements = {
        **REQUIREMENTS,
        "field_id": "SL-PADDY-SLOW",
    }

    _, models = use_orchestrator(
        vector_store,
        specialist_timeout_s=0.05,
        orchestrator=[
            calls(("save_requirements", slow_requirements)),
            calls((
                "ask_farm_context_agent",
                {"task": "Check the NDVI trend over 14 days"},
            )),
            AIMessage(
                content=(
                    "Satellite analysis is unavailable. "
                    "I cannot reliably assess field stress."
                )
            ),
        ],
        farm_context=[
            calls((
                "get_satellite_analysis",
                {
                    "field_id": "SL-PADDY-SLOW",
                    "comparison_days": 14,
                },
            )),
            AIMessage(content="The satellite analysis is complete."),
        ],
    )

    body = chat(
        client,
        "Is my SL-PADDY-SLOW field stressed?",
    )

    # The farm-context specialist attempted its tool.
    assert models["farm_context"].calls >= 1

    # The 350 ms satellite operation exceeded the 50 ms deadline.
    assert body["missing"] == ["farm_context"]

    assert "timed out" in (
        body["findings"]["farm_context"]["summary"]
    )

    assert body["findings"]["farm_context"]["data"] == {}

    # The orchestrator continued and returned a farmer-facing answer.
    assert body["answer"].startswith(
        "Satellite analysis is unavailable."
    )

    assert "Farm Context" in body["answer"]
    assert "The answer may be incomplete." in body["answer"]



def test_advisory_failure_is_reported_as_missing(
    client, vector_store
):
    use_orchestrator(
        vector_store,
        orchestrator=[
            calls((
                "ask_advisory_agent",
                {"decision": "Should I spray today?"},
            )),
        ],
        advisory=[],  # No replies -> specialist raises
    )

    body = chat(
        client,
        "Should I spray my field today?",
    )

    assert "advisory" in body["missing"]
    assert body["findings"]["advisory"]["data"] == {}
    assert body["findings"]["advisory"]["summary"].startswith(
        "This agent failed"
    )
    assert "Advisory" in body["answer"]
    assert "unavailable" in body["answer"]



def test_advisory_success_preserves_previous_specialist_failure(
    client, vector_store
):
    _, models = use_orchestrator(
        vector_store,
        orchestrator=[
            calls(("save_requirements", REQUIREMENTS)),
            calls((
                "ask_weather_agent",
                {"task": "Check rain before spraying"},
            )),
            calls((
                "ask_advisory_agent",
                {"decision": "Should the farmer spray today?"},
            )),
        ],
        weather=[],  # Weather Agent raises an exception.
        advisory=[
            AIMessage(
                content=(
                    "I cannot confirm whether spraying is safe "
                    "without the latest weather information."
                )
            )
        ],
    )

    body = chat(
        client,
        "Should I spray my Minneriya field today?",
    )

    # Weather failed, even though Advisory succeeded.
    assert body["missing"] == ["weather"]

    # Successful Advisory execution does not add a failure finding.
    assert "advisory" not in body["findings"]

    # Advisory actually ran and completed successfully.
    assert models["advisory"].calls == 1
    assert body["tools_called"][-1] == "ask_advisory_agent"

    # The farmer receives the response plus a missing-evidence warning.
    assert body["answer"].startswith(
        "I cannot confirm whether spraying is safe"
    )
    assert "Weather" in body["answer"]
    assert "The answer may be incomplete." in body["answer"]

    # Advisory was informed that Weather had failed.
    advisory_input = models["advisory"].received[0][-1].text
    assert "weather:" in advisory_input
    assert "This agent failed" in advisory_input


def test_satellite_source_failure_is_not_treated_as_success(
    client, vector_store
):
    failed_requirements = {
        **REQUIREMENTS,
        "field_id": "SL-PADDY-SAT-FAIL",
    }

    use_orchestrator(
        vector_store,
        orchestrator=[
            calls(("save_requirements", failed_requirements)),
            calls((
                "ask_farm_context_agent",
                {"task": "Check satellite NDVI trend"},
            )),
            AIMessage(
                content="Satellite evidence is unavailable."
            ),
        ],
        farm_context=[
            calls((
                "get_satellite_analysis",
                {
                    "field_id": "SL-PADDY-SAT-FAIL",
                    "comparison_days": 14,
                },
            )),
            AIMessage(
                content=(
                    "The satellite source is unavailable. "
                    "I cannot assess the NDVI trend."
                )
            ),
        ],
    )

    body = chat(
        client,
        "Is my SL-PADDY-SAT-FAIL field stressed?",
    )

    assert body["missing"] == ["farm_context"]
    assert body["findings"]["farm_context"]["data"] == {}
    assert "Farm Context" in body["answer"]
    assert body["tools_called"] == [
        "save_requirements",
        "ask_farm_context_agent",
    ]
    assert "unavailable" in body["answer"].lower()
    assert "The answer may be incomplete." in body["answer"]

    assert "The satellite source is unavailable" in (
        body["findings"]["farm_context"]["summary"]
    )

    assert "AttributeError" not in (
        body["findings"]["farm_context"]["summary"]
    )


def test_weather_source_failure_is_not_treated_as_success(
    client, vector_store
):
    failed_requirements = {
        **REQUIREMENTS,
        "field_id": "SL-PADDY-WEATHER-FAIL",
    }

    use_orchestrator(
        vector_store,
        orchestrator=[
            calls(("save_requirements", failed_requirements)),
            calls((
                "ask_weather_agent",
                {"task": "Check recent rain and forecast"},
            )),
            AIMessage(
                content="Weather evidence is unavailable."
            ),
        ],
        weather=[
            calls((
                "get_weather_context",
                {"field_id": "SL-PADDY-WEATHER-FAIL"},
            )),
            AIMessage(
                content=(
                    "The weather source is unavailable. "
                    "I cannot verify recent rainfall."
                )
            ),
        ],
    )

    body = chat(
        client,
        "What is the rainfall forecast for "
        "SL-PADDY-WEATHER-FAIL?",
    )

    assert body["tools_called"] == [
        "save_requirements",
        "ask_weather_agent",
    ]

    assert body["missing"] == ["weather"]
    assert body["findings"]["weather"]["data"] == {}
    assert "unavailable" in body["answer"].lower()
    assert "Weather" in body["answer"]
    assert "The answer may be incomplete." in body["answer"]
    assert "The weather source is unavailable" in (
        body["findings"]["weather"]["summary"]
    )
    assert "AttributeError" not in (
        body["findings"]["weather"]["summary"]
    )



def test_knowledge_rejects_unsupported_citation(
    client,
    vector_store,
):
    upload(
        client,
        "fertiliser_subsidy_circular_2026.pdf",
        "policy",
    )

    valid_id = next(iter(vector_store.store))
    invalid_id = f"f {valid_id}"

    use_orchestrator(
        vector_store,
        orchestrator=[
            calls((
                "ask_knowledge_agent",
                {"question": "When do subsidy claims close?"},
            )),
            AIMessage(
                content=(
                    "The knowledge answer could not be verified."
                )
            ),
        ],
        knowledge=[
            calls((
                "search_knowledge",
                {
                    "query": "subsidy claim deadline",
                    "category": "policy",
                },
            )),
            calls((
                "CitedAnswer",
                {
                    "found": True,
                    "sentences": [
                        {
                            "sentence": (
                                "Claims close on 15 November 2026."
                            ),
                            "citations": [invalid_id],
                        },
                    ],
                },
            )),
            # Recovery attempt searches again.
            calls((
                "search_knowledge",
                {
                    "query": "subsidy claim deadline",
                    "category": "policy",
                },
            )),
            # Recovery also produces an unsupported citation.
            calls((
                "CitedAnswer",
                {
                    "found": True,
                    "sentences": [
                        {
                            "sentence": (
                                "Claims close on 15 November 2026."
                            ),
                            "citations": [invalid_id],
                        },
                    ],
                },
            )),

        ],
    )

    body = chat(client, "When do subsidy claims close?")

    finding = body["findings"]["knowledge"]

    assert finding["status"] == "failed"
    assert finding["data"]["found"] is False
    assert finding["data"]["citations"] == []
    assert "unsupported citations" in finding["summary"]

    assert body["missing"] == ["knowledge"]
    assert valid_id not in finding["summary"]


def test_final_answer_preserves_verified_knowledge_citations(
    client,
    vector_store,
):
    upload(
        client,
        "fertiliser_subsidy_circular_2026.pdf",
        "policy",
    )

    valid_id = next(iter(vector_store.store))
    corrupted_id = f"f {valid_id}"

    use_orchestrator(
        vector_store,
        orchestrator=[
            calls((
                "ask_knowledge_agent",
                {"question": "When do subsidy claims close?"},
            )),
            AIMessage(
                content=(
                    "Claims close on 15 November 2026. "
                    f"[{corrupted_id}]"
                )
            ),
        ],
        knowledge=[
            calls((
                "search_knowledge",
                {
                    "query": "subsidy claim deadline",
                    "category": "policy",
                },
            )),
            calls((
                "CitedAnswer",
                {
                    "found": True,
                    "sentences": [
                        {
                            "sentence": (
                                "Claims close on 15 November 2026."
                            ),
                            "citations": [valid_id],
                        },
                    ],
                },
            )),
        ],
    )

    body = chat(client, "When do subsidy claims close?")

    assert body["answer"] == (
        f"Claims close on 15 November 2026. [{valid_id}]"
    )

    assert body["findings"]["knowledge"]["data"]["citations"] == [
        valid_id
    ]

    assert body["missing"] == []
    assert f"[{corrupted_id}]" not in body["answer"]



def test_final_answer_preserves_historical_disclosure(
    client,
    vector_store,
):
    upload(
        client,
        "fertiliser_subsidy_circular_2026.pdf",
        "policy",
    )

    valid_id = next(iter(vector_store.store))

    specialist_sentence = (
        "According to the fictional historical circular, "
        "claims close on 15 November 2026."
    )

    use_orchestrator(
        vector_store,
        orchestrator=[
            calls((
                "ask_knowledge_agent",
                {
                    "question": "When do subsidy claims close?",
                },
            )),
            AIMessage(
                content=(
                    "Claims close on 15 November 2026. "
                    f"[{valid_id}]"
                )
            ),
        ],
        knowledge=[
            calls((
                "search_knowledge",
                {
                    "query": "subsidy claim deadline",
                    "category": "policy",
                },
            )),
            calls((
                "CitedAnswer",
                {
                    "found": True,
                    "sentences": [
                        {
                            "sentence": specialist_sentence,
                            "citations": [valid_id],
                        },
                    ],
                },
            )),
        ],
    )

    body = chat(client, "When do subsidy claims close?")

    assert body["answer"] == (
        f"{specialist_sentence} [{valid_id}]"
    )

    assert "fictional historical" in body["answer"]
    assert body["missing"] == []
    assert body["tools_called"] == ["ask_knowledge_agent"]



def test_knowledge_recovers_from_unsupported_citation(
    client,
    vector_store,
):
    upload(
        client,
        "fertiliser_subsidy_circular_2026.pdf",
        "policy",
    )

    valid_id = next(iter(vector_store.store))
    invalid_id = f"f {valid_id}"

    use_orchestrator(
        vector_store,
        orchestrator=[
            calls((
                "ask_knowledge_agent",
                {"question": "When do subsidy claims close?"},
            )),
            AIMessage(
                content="Claims close on 15 November 2026."
            ),
        ],
        knowledge=[
            # First attempt: retrieve a real passage.
            calls((
                "search_knowledge",
                {
                    "query": "subsidy claim deadline",
                    "category": "policy",
                },
            )),
            # First attempt: use an invalid citation.
            calls((
                "CitedAnswer",
                {
                    "found": True,
                    "sentences": [
                        {
                            "sentence": (
                                "Claims close on 15 November 2026."
                            ),
                            "citations": [invalid_id],
                        },
                    ],
                },
            )),
            # Recovery attempt: search again.
            calls((
                "search_knowledge",
                {
                    "query": "subsidy claim deadline",
                    "category": "policy",
                },
            )),
            # Recovery attempt: cite the actual retrieved ID.
            calls((
                "CitedAnswer",
                {
                    "found": True,
                    "sentences": [
                        {
                            "sentence": (
                                "Claims close on 15 November 2026."
                            ),
                            "citations": [valid_id],
                        },
                    ],
                },
            )),
        ],
    )

    body = chat(client, "When do subsidy claims close?")
    finding = body["findings"]["knowledge"]

    assert finding.get("status") is None
    assert finding["data"]["found"] is True
    assert finding["data"]["citations"] == [valid_id]

    assert valid_id in finding["summary"]
    assert invalid_id not in finding["summary"]

    assert body["missing"] == []
    assert body["answer"] == finding["summary"]
    assert body["tools_called"] == ["ask_knowledge_agent"]



def test_knowledge_reviews_evidence_after_found_false(
    client,
    vector_store,
):
    upload(
        client,
        "fertiliser_subsidy_circular_2026.pdf",
        "policy",
    )

    valid_id = next(iter(vector_store.store))

    use_orchestrator(
        vector_store,
        orchestrator=[
            calls((
                "ask_knowledge_agent",
                {"question": "When do subsidy claims close?"},
            )),
            AIMessage(content="The claim deadline is available."),
        ],
        knowledge=[
            # Initial search retrieves evidence.
            calls((
                "search_knowledge",
                {
                    "query": "subsidy claim deadline",
                    "category": "policy",
                },
            )),
            # FieldOracle initially overlooks it.
            calls((
                "CitedAnswer",
                {
                    "found": False,
                    "sentences": [],
                },
            )),
            # One review attempt searches again.
            calls((
                "search_knowledge",
                {
                    "query": "subsidy claim deadline",
                    "category": "policy",
                },
            )),
            calls((
                "CitedAnswer",
                {
                    "found": True,
                    "sentences": [
                        {
                            "sentence": (
                                "Claims close on 15 November 2026."
                            ),
                            "citations": [valid_id],
                        },
                    ],
                },
            )),
        ],
    )

    body = chat(client, "When do subsidy claims close?")
    finding = body["findings"]["knowledge"]

    assert finding.get("status") is None
    assert finding["data"]["found"] is True
    assert finding["data"]["citations"] == [valid_id]
    assert body["missing"] == []
    assert body["answer"] == finding["summary"]



def test_knowledge_does_not_retry_without_retrieved_evidence(
    client,
    vector_store,
):
    _, models = use_orchestrator(
        vector_store,
        orchestrator=[
            calls((
                "ask_knowledge_agent",
                {"question": "What does an unknown policy say?"},
            )),
            AIMessage(
                content="The knowledge base does not cover this."
            ),
        ],
        knowledge=[
            calls((
                "search_knowledge",
                {
                    "query": "unknown policy",
                    "category": "policy",
                },
            )),
            calls((
                "CitedAnswer",
                {
                    "found": False,
                    "sentences": [],
                },
            )),
        ],
    )

    body = chat(client, "What does an unknown policy say?")

    finding = body["findings"]["knowledge"]

    assert finding["data"]["found"] is False
    assert finding["data"]["citations"] == []
    assert finding.get("status") is None
    assert body["missing"] == []

    assert len(models["knowledge"].received) == 2



def test_farm_context_failure_preserves_weather_and_missing_evidence(
    client, vector_store
):
    """A failed satellite specialist must not discard weather evidence."""
    _, models = use_orchestrator(
        vector_store,
        orchestrator=[
            calls(("save_requirements", REQUIREMENTS)),
            calls(
                (
                    "ask_farm_context_agent",
                    {"task": "Check whether satellite imagery is reliable"},
                ),
                (
                    "ask_weather_agent",
                    {"task": "Check recent rainfall"},
                ),
            ),
            AIMessage(
                content=(
                    "Satellite evidence is unavailable, so I cannot "
                    "determine image quality or make an NDVI assessment. "
                    "Weather information indicates heavy rain. "
                    "Please inspect the field when safe."
                )
            ),
        ],
        farm_context=[],  # Simulate a failed specialist.
        weather=[
            AIMessage(
                content="Heavy rain was recorded during the past week."
            )
        ],
    )

    body = chat(
        client,
        "Can satellite images reliably show whether "
        "my Minneriya field is stressed?",
    )

    # The orchestrator attempted both specialists.
    assert len(models["farm_context"].received) >= 1
    # Weather successfully completed.
    assert models["weather"].calls >= 1

    # Farm Context failed but Weather succeeded.
    assert body["missing"] == ["farm_context"]

    assert "farm_context" in body["findings"]
    assert body["findings"]["farm_context"]["data"] == {}

    assert "weather" in body["findings"]
    assert "Heavy rain" in body["findings"]["weather"]["summary"]

    # Successful evidence remains available.
    assert "heavy rain" in body["answer"].lower()

    # The scripted farmer-facing response preserves uncertainty.
    assert "satellite evidence is unavailable" in body["answer"].lower()
    assert "cannot determine image quality" in body["answer"].lower()

    # The API adds a missing-specialist warning.
    assert "Farm Context" in body["answer"]
    assert "The answer may be incomplete." in body["answer"]

    # Both specialist calls are recorded.
    assert "ask_farm_context_agent" in body["tools_called"]
    assert "ask_weather_agent" in body["tools_called"]

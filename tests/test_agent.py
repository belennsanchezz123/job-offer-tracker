"""Agent tests run offline with a fake MCP server and a fake LLM."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from tracker.agent import allowed_tools, run_agent
from tracker.llm import OpenAIProvider


def tool(name):
    return SimpleNamespace(name=name, description=f"{name} tool",
                           inputSchema={"type": "object", "properties": {}})


class FakeSession:
    """Imitates an MCP server with read and write tools."""

    def __init__(self):
        self.called = []

    async def list_tools(self):
        names = ["search_jobs", "get_job_details", "send_message", "connect_with_person"]
        return SimpleNamespace(tools=[tool(n) for n in names])

    async def call_tool(self, name, arguments):
        self.called.append(name)
        text = {"search_jobs": "Job 1: AI Specialist, id=1",
                "get_job_details": "AI Specialist in Dubai. Skills: Python, NLP."}[name]
        return SimpleNamespace(content=[SimpleNamespace(text=text)], isError=False)


def call(i, name, args=None):
    return SimpleNamespace(id=f"c{i}", function=SimpleNamespace(name=name, arguments=json.dumps(args or {})))


class FakeLLM:
    """Plays a fixed script of tool calls, then stops."""

    def __init__(self, script):
        self.script = list(script)
        self.seen_tools = None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.seen_tools = [t["function"]["name"] for t in kwargs["tools"]]
        calls = self.script.pop(0) if self.script else None
        msg = SimpleNamespace(content=None, tool_calls=calls)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


def test_only_read_tools_are_offered():
    tools = allowed_tools(asyncio.run(FakeSession().list_tools()).tools)
    assert {t["name"] for t in tools} == {"search_jobs", "get_job_details"}


def test_agent_collects_offers():
    llm = FakeLLM([[call(1, "search_jobs", {"keywords": "AI", "location": "Dubai"})],
                   [call(2, "get_job_details", {"job_id": "1"})]])
    session = FakeSession()
    offers = asyncio.run(run_agent(session, OpenAIProvider(client=llm), "AI jobs in Dubai"))
    assert offers == ["AI Specialist in Dubai. Skills: Python, NLP."]
    assert "send_message" not in llm.seen_tools


def test_write_tools_are_blocked_even_if_requested():
    llm = FakeLLM([[call(1, "send_message", {"text": "hi"})],
                   [call(2, "get_job_details", {"job_id": "1"})]])
    session = FakeSession()
    asyncio.run(run_agent(session, OpenAIProvider(client=llm), "AI jobs"))
    assert "send_message" not in session.called


def test_offer_limit_is_respected():
    script = [[call(i, "get_job_details", {"job_id": str(i)})] for i in range(10)]
    offers = asyncio.run(run_agent(FakeSession(), OpenAIProvider(client=FakeLLM(script)), "AI jobs", max_offers=3))
    assert len(offers) == 3


def test_server_without_details_tool_fails_clearly():
    class NoDetails(FakeSession):
        async def list_tools(self):
            return SimpleNamespace(tools=[tool("search_jobs")])

    with pytest.raises(RuntimeError):
        asyncio.run(run_agent(NoDetails(), OpenAIProvider(client=FakeLLM([])), "AI jobs"))


def test_preferences_reach_the_agent():
    llm = FakeLLM([])
    seen = {}
    original = llm._create

    def spy(**kwargs):
        seen["messages"] = kwargs["messages"]
        return original(**kwargs)

    llm.chat.completions.create = spy
    asyncio.run(run_agent(FakeSession(), OpenAIProvider(client=llm), "AI jobs", preferences="Roles: Fraud Data Scientist"))
    assert "Fraud Data Scientist" in seen["messages"][1]["content"]


def test_personal_preferences_are_never_committed():
    from pathlib import Path

    gitignore = (Path(__file__).parent.parent / ".gitignore").read_text()
    assert "data/preferences.md" in gitignore


class RecordingSession(FakeSession):
    """Also records the arguments sent to each tool."""

    def __init__(self):
        super().__init__()
        self.args = []

    async def call_tool(self, name, arguments):
        self.args.append((name, arguments))
        return await super().call_tool(name, arguments)


def test_searches_are_capped_and_use_one_page():
    llm = FakeLLM([[call(i, "search_jobs", {"keywords": f"k{i}", "max_pages": 5}) for i in range(10)]])
    session = RecordingSession()
    asyncio.run(run_agent(session, OpenAIProvider(client=llm), "AI jobs", max_searches=4))
    searches = [a for n, a in session.args if n == "search_jobs"]
    assert len(searches) == 4  # the other 6 were blocked in code
    assert all(a["max_pages"] == 1 for a in searches)  # the LLM cannot raise it
    assert all(a["date_posted"] == "past_week" for a in searches)


def test_seen_job_ids_are_not_opened_again():
    llm = FakeLLM([[call(1, "get_job_details", {"job_id": "111"}),
                    call(2, "get_job_details", {"job_id": "222"})]])
    session = RecordingSession()
    seen = {"111"}
    offers = asyncio.run(run_agent(session, OpenAIProvider(client=llm), "AI jobs", seen_ids=seen))
    opened = [a["job_id"] for n, a in session.args if n == "get_job_details"]
    assert opened == ["222"] and len(offers) == 1
    assert seen == {"111", "222"}  # the new id is remembered for the next run

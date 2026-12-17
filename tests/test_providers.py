"""The same pipeline and agent must work with Claude (Anthropic) too.

A fake Anthropic client imitates the real answer format: a list of
content blocks ("text" or "tool_use"), with the system prompt in its own field.
"""

import asyncio
import json
from types import SimpleNamespace

import pytest

from tracker.agent import run_agent
from tracker.extract import extract_offer
from tracker.llm import AnthropicProvider, get_llm, parse_json
from test_agent import FakeSession

OFFER = {"title": "AI Specialist", "company": "Nova", "location": "Dubai",
         "salary": None, "remote": False, "skills": ["Python"]}


def text_block(text):
    return SimpleNamespace(type="text", text=text)


def tool_block(i, name, args=None):
    return SimpleNamespace(type="tool_use", id=f"t{i}", name=name, input=args or {})


class FakeAnthropic:
    """Answers with a fixed script of content-block lists, then a final text."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})  # snapshot
        content = self.script.pop(0) if self.script else [text_block("Done.")]
        return SimpleNamespace(content=content)


def test_extract_works_with_claude():
    # Claude has no JSON mode, so it may wrap the JSON in ```json fences.
    fake = FakeAnthropic([[text_block("```json\n" + json.dumps(OFFER) + "\n```")]])
    offer = extract_offer("some offer", llm=AnthropicProvider(client=fake, model="m"))
    assert offer.title == "AI Specialist"
    sent = fake.calls[0]
    assert "SECURITY" in sent["system"]  # system prompt goes in its own field
    assert sent["messages"][0]["content"].startswith("<job_offer>")


def test_agent_works_with_claude_and_blocks_write_tools():
    fake = FakeAnthropic([
        [tool_block(1, "send_message", {"text": "hi"}), tool_block(2, "search_jobs", {"keywords": "AI"})],
        [tool_block(3, "get_job_details", {"job_id": "1"})],
    ])
    session = FakeSession()
    offers = asyncio.run(run_agent(session, AnthropicProvider(client=fake, model="m"), "AI jobs"))
    assert offers == ["AI Specialist in Dubai. Skills: Python, NLP."]
    assert "send_message" not in session.called
    # Only read-only tools were offered, in Anthropic's format (input_schema).
    offered = {t["name"] for t in fake.calls[0]["tools"]}
    assert offered == {"search_jobs", "get_job_details"}
    assert "input_schema" in fake.calls[0]["tools"][0]
    # Both results of the first step went back together in one user message.
    results = fake.calls[1]["messages"][-1]
    assert results["role"] == "user"
    assert [r["tool_use_id"] for r in results["content"]] == ["t1", "t2"]


def test_parse_json_rejects_answers_without_json():
    with pytest.raises(ValueError):
        parse_json("Sorry, I cannot help with that.")


def test_unknown_provider_fails_clearly(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    with pytest.raises(ValueError, match="Unknown LLM_PROVIDER"):
        get_llm()

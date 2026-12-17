"""One small interface for two LLM providers: OpenAI and Anthropic (Claude).

The rest of the project never talks to a provider directly. It only uses:

    llm.complete_json(system, user)      -> str   (one question, JSON answer)
    chat = llm.start_chat(system, user)           (a conversation for the agent)
    chat.step(tools)                     -> list[ToolCall]
    chat.add_results({call_id: text})

Each provider translates these calls into its own API format, so switching
provider is one line in .env:  LLM_PROVIDER=openai  or  LLM_PROVIDER=anthropic
"""

import json
import os
from dataclasses import dataclass

DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-haiku-5-5",
}


@dataclass
class ToolCall:
    """A tool call in a provider-neutral shape."""

    id: str
    name: str
    args: dict


def parse_json(text: str) -> dict:
    """Read a JSON object even if the model wrapped it in ```json fences."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("The model did not return a JSON object.")
    return json.loads(text[start : end + 1])


# --------------------------------------------------------------------------- OpenAI


class OpenAIProvider:
    name = "openai"

    def __init__(self, client=None, model: str | None = None):
        if client is None:
            from openai import OpenAI  # imported here so tests run without the package

            client = OpenAI()  # reads OPENAI_API_KEY from the environment
        self.client = client
        self.model = model or DEFAULT_MODELS["openai"]

    def complete_json(self, system: str, user: str) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            response_format={"type": "json_object"},  # OpenAI's JSON mode
            temperature=0,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
        )
        return response.choices[0].message.content

    def start_chat(self, system: str, user: str) -> "OpenAIChat":
        return OpenAIChat(self, system, user)


class OpenAIChat:
    def __init__(self, provider: OpenAIProvider, system: str, user: str):
        self.p = provider
        # OpenAI: the system prompt is just the first message.
        self.messages = [{"role": "system", "content": system},
                         {"role": "user", "content": user}]

    def step(self, tools: list[dict]) -> list[ToolCall]:
        openai_tools = [{"type": "function",
                         "function": {"name": t["name"], "description": t["description"],
                                      "parameters": t["schema"]}} for t in tools]
        response = self.p.client.chat.completions.create(
            model=self.p.model, messages=self.messages, tools=openai_tools, temperature=0,
        )
        msg = response.choices[0].message
        calls = msg.tool_calls or []
        self.messages.append({
            "role": "assistant",
            "content": msg.content,
            "tool_calls": [{"id": c.id, "type": "function",
                            "function": {"name": c.function.name,
                                         "arguments": c.function.arguments}} for c in calls],
        } if calls else {"role": "assistant", "content": msg.content})
        # OpenAI sends the arguments as a JSON string.
        return [ToolCall(c.id, c.function.name, json.loads(c.function.arguments or "{}"))
                for c in calls]

    def add_results(self, results: dict[str, str]) -> None:
        # OpenAI: one "tool" message per result.
        for call_id, text in results.items():
            self.messages.append({"role": "tool", "tool_call_id": call_id, "content": text})


# ------------------------------------------------------------------------ Anthropic


class AnthropicProvider:
    name = "anthropic"
    max_tokens = 2048  # Anthropic requires a limit on the answer length

    def __init__(self, client=None, model: str | None = None):
        if client is None:
            from anthropic import Anthropic

            client = Anthropic()  # reads ANTHROPIC_API_KEY from the environment
        self.client = client
        self.model = model or DEFAULT_MODELS["anthropic"]

    def complete_json(self, system: str, user: str) -> str:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,  # Anthropic: the system prompt is a separate field
            messages=[{"role": "user", "content": user}],
        )
        # The answer is a list of blocks; keep the text ones.
        return "".join(b.text for b in response.content if b.type == "text")

    def start_chat(self, system: str, user: str) -> "AnthropicChat":
        return AnthropicChat(self, system, user)


class AnthropicChat:
    def __init__(self, provider: AnthropicProvider, system: str, user: str):
        self.p = provider
        self.system = system
        self.messages = [{"role": "user", "content": user}]

    def step(self, tools: list[dict]) -> list[ToolCall]:
        anthropic_tools = [{"name": t["name"], "description": t["description"],
                            "input_schema": t["schema"]} for t in tools]
        response = self.p.client.messages.create(
            model=self.p.model, max_tokens=self.p.max_tokens, system=self.system,
            messages=self.messages, tools=anthropic_tools,
        )
        # The assistant turn (text + tool_use blocks) must go back into the history.
        self.messages.append({"role": "assistant", "content": response.content})
        # Anthropic sends the arguments already as a dict.
        return [ToolCall(b.id, b.name, dict(b.input))
                for b in response.content if b.type == "tool_use"]

    def add_results(self, results: dict[str, str]) -> None:
        # Anthropic: all results go together in ONE "user" message.
        self.messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": call_id, "content": text}
            for call_id, text in results.items()
        ]})


# --------------------------------------------------------------------------- factory

PROVIDERS = {"openai": OpenAIProvider, "anthropic": AnthropicProvider}


def get_llm(provider: str | None = None, model: str | None = None):
    """Build the provider chosen in .env (LLM_PROVIDER, LLM_MODEL)."""
    provider = (provider or os.getenv("LLM_PROVIDER", "openai")).lower()
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown LLM_PROVIDER '{provider}'. Use: {', '.join(PROVIDERS)}")
    model = model or os.getenv("LLM_MODEL") or None
    return PROVIDERS[provider](model=model)

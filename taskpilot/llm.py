"""Zero-dependency multi-provider LLM client for TaskPilot.

Supports OpenAI, OpenAI-compatible gateways (Ollama, LM Studio, OpenRouter, Azure),
Anthropic Claude, and Google Gemini using Python's standard library.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol

from .config import TaskPilotConfig


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


class LLMClient(Protocol):
    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        ...


def _post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout: int = 120,
    max_retries: int = 3,
) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            if exc.code in (429, 502, 503, 504) and attempt < max_retries:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"Erro HTTP {exc.code} da API LLM: {detail}") from exc
        except urllib.error.URLError as exc:
            if attempt < max_retries:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"Erro de conexão com a API LLM: {exc.reason}") from exc
    raise RuntimeError("Falha inesperada ao contactar a API LLM.")


class OpenAICompatibleClient:
    """Client for OpenAI, Ollama (/v1), OpenRouter, LM Studio, and compatible endpoints."""

    def __init__(self, api_key: str, model: str, base_url: str = "", temperature: float = 0.2) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.temperature = temperature

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        url = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        data = _post_json(url, payload, headers)
        choice = data["choices"][0]["message"]
        content = choice.get("content") or ""
        calls: list[ToolCall] = []
        for raw_call in choice.get("tool_calls") or []:
            fn = raw_call.get("function", {})
            raw_args = fn.get("arguments", "{}")
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except json.JSONDecodeError:
                parsed_args = {}
            calls.append(
                ToolCall(
                    id=raw_call.get("id", f"call_{len(calls)}"),
                    name=fn.get("name", ""),
                    arguments=parsed_args,
                )
            )
        return LLMResponse(content=content, tool_calls=calls, raw=data)


class AnthropicClient:
    """Client for Anthropic Messages API with tool use."""

    def __init__(self, api_key: str, model: str, base_url: str = "", temperature: float = 0.2) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = (base_url or "https://api.anthropic.com/v1").rstrip("/")
        self.temperature = temperature

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        system_prompt = ""
        converted: list[dict[str, Any]] = []
        for msg in messages:
            role = msg["role"]
            if role == "system":
                system_prompt += (msg.get("content") or "") + "\n"
            elif role == "tool":
                converted.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": msg.get("tool_call_id", "call_0"),
                                "content": msg.get("content", ""),
                            }
                        ],
                    }
                )
            elif role == "assistant" and msg.get("tool_calls"):
                blocks: list[dict[str, Any]] = []
                if msg.get("content"):
                    blocks.append({"type": "text", "text": msg["content"]})
                for tc in msg["tool_calls"]:
                    fn = tc["function"]
                    args = json.loads(fn["arguments"]) if isinstance(fn["arguments"], str) else fn["arguments"]
                    blocks.append(
                        {"type": "tool_use", "id": tc["id"], "name": fn["name"], "input": args}
                    )
                converted.append({"role": "assistant", "content": blocks})
            else:
                converted.append({"role": role, "content": msg.get("content", "")})

        anthropic_tools = [
            {
                "name": t["function"]["name"],
                "description": t["function"].get("description", ""),
                "input_schema": t["function"].get("parameters", {"type": "object", "properties": {}}),
            }
            for t in tools
        ]

        payload: dict[str, Any] = {
            "model": self.model,
            "max_tokens": 4096,
            "temperature": self.temperature,
            "system": system_prompt.strip(),
            "messages": converted,
        }
        if anthropic_tools:
            payload["tools"] = anthropic_tools

        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }
        data = _post_json(f"{self.base_url}/messages", payload, headers)

        text_parts: list[str] = []
        calls: list[ToolCall] = []
        for block in data.get("content", []):
            if block.get("type") == "text":
                text_parts.append(block.get("text", ""))
            elif block.get("type") == "tool_use":
                calls.append(
                    ToolCall(
                        id=block.get("id", f"call_{len(calls)}"),
                        name=block.get("name", ""),
                        arguments=block.get("input", {}),
                    )
                )
        return LLMResponse(content="\n".join(text_parts).strip(), tool_calls=calls, raw=data)


class GeminiClient:
    """Client for Google Gemini GenerateContent REST API with function calling."""

    def __init__(self, api_key: str, model: str, base_url: str = "", temperature: float = 0.2) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = (base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        self.temperature = temperature

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        system_parts: list[dict[str, str]] = []
        contents: list[dict[str, Any]] = []

        for msg in messages:
            role = msg["role"]
            if role == "system":
                system_parts.append({"text": msg.get("content", "")})
            elif role == "user":
                contents.append({"role": "user", "parts": [{"text": msg.get("content", "")}]})
            elif role == "assistant":
                parts: list[dict[str, Any]] = []
                if msg.get("content"):
                    parts.append({"text": msg["content"]})
                for tc in msg.get("tool_calls") or []:
                    fn = tc["function"]
                    args = json.loads(fn["arguments"]) if isinstance(fn["arguments"], str) else fn["arguments"]
                    parts.append({"functionCall": {"name": fn["name"], "args": args}})
                if parts:
                    contents.append({"role": "model", "parts": parts})
            elif role == "tool":
                contents.append(
                    {
                        "role": "user",
                        "parts": [
                            {
                                "functionResponse": {
                                    "name": msg.get("name", "tool"),
                                    "response": {"result": msg.get("content", "")},
                                }
                            }
                        ],
                    }
                )

        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": self.temperature},
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": system_parts}
        if tools:
            payload["tools"] = [
                {
                    "functionDeclarations": [
                        {
                            "name": t["function"]["name"],
                            "description": t["function"].get("description", ""),
                            "parameters": t["function"].get("parameters", {"type": "object", "properties": {}}),
                        }
                        for t in tools
                    ]
                }
            ]

        url = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"
        data = _post_json(url, payload, {"Content-Type": "application/json"})

        candidates = data.get("candidates") or []
        if not candidates:
            return LLMResponse(content="", raw=data)

        text_parts: list[str] = []
        calls: list[ToolCall] = []
        for part in candidates[0].get("content", {}).get("parts", []):
            if "text" in part:
                text_parts.append(part["text"])
            elif "functionCall" in part:
                fc = part["functionCall"]
                calls.append(
                    ToolCall(
                        id=f"gemini_call_{len(calls)}",
                        name=fc.get("name", ""),
                        arguments=fc.get("args", {}),
                    )
                )
        return LLMResponse(content="\n".join(text_parts).strip(), tool_calls=calls, raw=data)


def create_llm_client(config: TaskPilotConfig) -> LLMClient:
    """Instantiate the configured LLM provider client."""
    provider = config.provider.lower()
    if provider == "anthropic":
        if not config.api_key:
            raise ValueError("ANTHROPIC_API_KEY não configurada no ambiente ou arquivo .env.")
        return AnthropicClient(config.api_key, config.model, config.base_url, config.temperature)

    if provider == "gemini":
        if not config.api_key:
            raise ValueError("GEMINI_API_KEY não configurada no ambiente ou arquivo .env.")
        return GeminiClient(config.api_key, config.model, config.base_url, config.temperature)

    if provider == "ollama":
        base_url = config.base_url or "http://localhost:11434/v1"
        return OpenAICompatibleClient(config.api_key or "ollama", config.model, base_url, config.temperature)

    if not config.api_key and provider == "openai":
        raise ValueError("OPENAI_API_KEY não configurada no ambiente ou arquivo .env.")
    return OpenAICompatibleClient(config.api_key, config.model, config.base_url, config.temperature)

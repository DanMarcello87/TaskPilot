"""Base classes for TaskPilot tools and registry."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ToolResult:
    """Structured output returned by any TaskPilot tool."""

    success: bool
    output: str
    error: str = ""
    artifacts: list[str] = field(default_factory=list)

    def to_message(self) -> str:
        payload: dict[str, Any] = {
            "success": self.success,
            "output": self.output,
        }
        if self.error:
            payload["error"] = self.error
        if self.artifacts:
            payload["artifacts"] = self.artifacts
        return json.dumps(payload, ensure_ascii=False)


@dataclass
class Tool:
    """Describes a callable capability exposed to the TaskPilot LLM."""

    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., ToolResult]

    def to_openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ToolRegistry:
    """Holds and dispatches all registered TaskPilot tools."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def list_tools(self) -> list[Tool]:
        return list(self._tools.values())

    def openai_schemas(self) -> list[dict[str, Any]]:
        return [tool.to_openai_schema() for tool in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        tool = self.get(name)
        if tool is None:
            return ToolResult(success=False, output="", error=f"Ferramenta desconhecida: {name}")
        try:
            return tool.handler(**arguments)
        except TypeError as exc:
            return ToolResult(success=False, output="", error=f"Argumentos inválidos para {name}: {exc}")
        except Exception as exc:
            return ToolResult(success=False, output="", error=f"Erro ao executar {name}: {exc}")

"""Tool registry assembly for TaskPilot."""

from __future__ import annotations

from pathlib import Path

from ..memory import OperationalMemory
from .base import Tool, ToolRegistry, ToolResult
from .computer import make_computer_tools
from .documents import make_document_tools
from .filesystem import make_filesystem_tools
from .shell import make_shell_tools
from .web import make_web_tools


def make_memory_tools(memory: OperationalMemory) -> list[Tool]:
    def memory_read(key: str) -> ToolResult:
        try:
            content = memory.read(key)
        except ValueError as exc:
            return ToolResult(success=False, output="", error=str(exc))
        return ToolResult(success=True, output=content or "(vazio)")

    def memory_append(key: str, entry: str) -> ToolResult:
        try:
            path = memory.append(key, entry, timestamp=True)
        except ValueError as exc:
            return ToolResult(success=False, output="", error=str(exc))
        return ToolResult(success=True, output=f"Registro salvo em {path.name}", artifacts=[str(path)])

    return [
        Tool(
            name="memory_read",
            description="Lê um arquivo da memória operacional (rules, memory, history, projects).",
            parameters={
                "type": "object",
                "properties": {
                    "key": {"type": "string", "enum": ["rules", "memory", "history", "projects"]},
                },
                "required": ["key"],
            },
            handler=memory_read,
        ),
        Tool(
            name="memory_append",
            description="Registra uma informação, decisão ou projeto na memória operacional (credenciais são automaticamente redigidas).",
            parameters={
                "type": "object",
                "properties": {
                    "key": {"type": "string", "enum": ["rules", "memory", "history", "projects"]},
                    "entry": {"type": "string", "description": "Texto a registrar."},
                },
                "required": ["key", "entry"],
            },
            handler=memory_append,
        ),
    ]


def build_default_registry(
    workspace: Path,
    memory: OperationalMemory,
    command_timeout: int = 60,
) -> ToolRegistry:
    registry = ToolRegistry()
    tool_groups = [
        make_shell_tools(workspace, default_timeout=command_timeout),
        make_filesystem_tools(workspace),
        make_document_tools(workspace),
        make_web_tools(),
        make_computer_tools(workspace),
        make_memory_tools(memory),
    ]
    for group in tool_groups:
        for tool in group:
            registry.register(tool)
    return registry


__all__ = ["Tool", "ToolRegistry", "ToolResult", "build_default_registry"]

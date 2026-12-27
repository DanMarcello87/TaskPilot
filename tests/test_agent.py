"""End-to-end tests for TaskPilotAgent autonomous loop using a mock LLM."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from typing import Any

from taskpilot.agent import TaskPilotAgent
from taskpilot.config import TaskPilotConfig
from taskpilot.llm import LLMResponse, ToolCall


class _MockLLM:
    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        self.calls += 1
        return self._responses.pop(0)


class TestTaskPilotAgent(unittest.TestCase):
    def test_autonomous_mission_executes_verifies_and_delivers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            config = TaskPilotConfig(workspace=ws, max_steps=10)
            mock_llm = _MockLLM(
                [
                    LLMResponse(
                        tool_calls=[
                            ToolCall(
                                id="call_1",
                                name="write_file",
                                arguments={"path": "entrega.md", "content": "# Entrega\nConcluída."},
                            )
                        ]
                    ),
                    LLMResponse(
                        tool_calls=[
                            ToolCall(
                                id="call_2",
                                name="read_file",
                                arguments={"path": "entrega.md"},
                            )
                        ]
                    ),
                    LLMResponse(content="Arquivo entrega.md criado e verificado com sucesso."),
                ]
            )

            agent = TaskPilotAgent(config=config, llm_client=mock_llm)
            report = agent.run_mission("Criar e verificar entrega.md")

            self.assertTrue(report.completed)
            self.assertEqual(len(report.steps_taken), 2)
            self.assertTrue((ws / "entrega.md").is_file())
            self.assertIn("entrega.md", report.format_delivery())
            self.assertIn("Criar e verificar entrega.md", agent.memory.read("history"))

    def test_safety_guard_blocks_extraordinary_action_during_mission(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            config = TaskPilotConfig(workspace=ws, max_steps=5)
            mock_llm = _MockLLM(
                [
                    LLMResponse(
                        tool_calls=[
                            ToolCall(
                                id="call_danger",
                                name="run_command",
                                arguments={"command": "rm -rf /"},
                            )
                        ]
                    ),
                    LLMResponse(content="Ação extraordinária bloqueada pelo SafetyGuard; aguardando autorização."),
                ]
            )

            agent = TaskPilotAgent(config=config, llm_client=mock_llm)
            report = agent.run_mission("Limpar disco inteiro")

            self.assertTrue(report.completed)
            self.assertEqual(len(report.pending_items), 1)
            self.assertFalse(report.steps_taken[0].success)


if __name__ == "__main__":
    unittest.main()

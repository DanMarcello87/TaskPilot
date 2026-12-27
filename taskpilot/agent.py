"""Core autonomous execution engine for TaskPilot."""

from __future__ import annotations

import json
import platform
from dataclasses import dataclass, field
from typing import Any, Callable

from .config import TaskPilotConfig
from .llm import LLMClient, create_llm_client
from .memory import OperationalMemory
from .prompts import build_system_prompt
from .safety import SafetyGuard
from .tools import ToolRegistry, build_default_registry


@dataclass
class StepRecord:
    step: int
    tool_name: str
    arguments: dict[str, Any]
    success: bool
    summary: str


@dataclass
class MissionReport:
    mission: str
    completed: bool
    final_response: str
    steps_taken: list[StepRecord] = field(default_factory=list)
    artifacts: list[str] = field(default_factory=list)
    pending_items: list[str] = field(default_factory=list)

    def format_delivery(self) -> str:
        """Format the final delivery report following TaskPilot's section 11 contract."""
        activities = (
            "\n".join(
                f"  {s.step}. `{s.tool_name}` — {'OK' if s.success else 'ERRO'}: {s.summary}"
                for s in self.steps_taken
            )
            or "  - Execução direta sem chamadas de ferramenta."
        )
        files = "\n".join(f"  - `{a}`" for a in sorted(set(self.artifacts))) or "  - Nenhum arquivo criado ou modificado."
        pending = "\n".join(f"  - {p}" for p in self.pending_items) or "  - Nenhuma pendência."

        return (
            "=== TASKPILOT — RELATÓRIO DE ENTREGA ===\n"
            f"Objetivo solicitado: {self.mission}\n"
            f"Status: {'CONCLUÍDO' if self.completed else 'INCOMPLETO'}\n\n"
            f"Atividades realizadas:\n{activities}\n\n"
            f"Arquivos criados ou modificados:\n{files}\n\n"
            f"Resultado alcançado:\n{self.final_response}\n\n"
            f"Eventuais pendências:\n{pending}\n"
            "========================================"
        )


class TaskPilotAgent:
    """Autonomous Plan -> Execute -> Resolve -> Verify -> Deliver computer agent."""

    def __init__(
        self,
        config: TaskPilotConfig,
        llm_client: LLMClient | None = None,
        registry: ToolRegistry | None = None,
        memory: OperationalMemory | None = None,
        safety: SafetyGuard | None = None,
        on_event: Callable[[str], None] | None = None,
    ) -> None:
        self.config = config
        self.memory = memory or OperationalMemory(config.workspace)
        self.memory.ensure_initialized()
        self.registry = registry or build_default_registry(
            config.workspace,
            self.memory,
            command_timeout=config.command_timeout,
        )
        self.safety = safety or SafetyGuard(auto_approve_routine=config.auto_approve_routine)
        self.llm = llm_client or create_llm_client(config)
        self.on_event = on_event

    def _emit(self, message: str) -> None:
        if self.on_event:
            self.on_event(message)

    def run_mission(self, mission: str) -> MissionReport:
        """Execute a complete mission autonomously and verify results before delivering."""
        os_name = f"{platform.system()} {platform.release()}"
        system_prompt = build_system_prompt(
            memory_context=self.memory.build_context(),
            workspace=str(self.config.workspace),
            os_name=os_name,
        )

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": mission},
        ]
        tools_schema = self.registry.openai_schemas()

        steps_taken: list[StepRecord] = []
        artifacts: list[str] = []
        pending_items: list[str] = []

        for step_idx in range(1, self.config.max_steps + 1):
            response = self.llm.chat(messages=messages, tools=tools_schema)

            if not response.tool_calls:
                final_text = response.content.strip() or "(Missão concluída sem mensagem adicional.)"
                self.memory.record_mission(
                    mission=mission,
                    status="CONCLUÍDA",
                    summary=final_text.splitlines()[0][:200],
                )
                return MissionReport(
                    mission=mission,
                    completed=True,
                    final_response=final_text,
                    steps_taken=steps_taken,
                    artifacts=artifacts,
                    pending_items=pending_items,
                )

            assistant_msg: dict[str, Any] = {
                "role": "assistant",
                "content": response.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                        },
                    }
                    for tc in response.tool_calls
                ],
            }
            messages.append(assistant_msg)

            for tc in response.tool_calls:
                self._emit(f"[Step {step_idx}] Executando {tc.name}...")
                approved, auth_msg = self.safety.authorize(tc.name, tc.arguments)
                if not approved:
                    result_payload = json.dumps(
                        {"success": False, "output": "", "error": auth_msg},
                        ensure_ascii=False,
                    )
                    steps_taken.append(
                        StepRecord(
                            step=step_idx,
                            tool_name=tc.name,
                            arguments=tc.arguments,
                            success=False,
                            summary=auth_msg,
                        )
                    )
                    pending_items.append(auth_msg)
                else:
                    tool_result = self.registry.execute(tc.name, tc.arguments)
                    result_payload = tool_result.to_message()
                    artifacts.extend(tool_result.artifacts)
                    summary_line = (tool_result.output if tool_result.success else tool_result.error).splitlines()[0][:160]
                    steps_taken.append(
                        StepRecord(
                            step=step_idx,
                            tool_name=tc.name,
                            arguments=tc.arguments,
                            success=tool_result.success,
                            summary=summary_line,
                        )
                    )

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tc.name,
                        "content": result_payload,
                    }
                )

        limit_msg = f"Limite máximo de {self.config.max_steps} etapas atingido antes da conclusão."
        pending_items.append(limit_msg)
        self.memory.record_mission(mission=mission, status="INCOMPLETA", summary=limit_msg)
        return MissionReport(
            mission=mission,
            completed=False,
            final_response=limit_msg,
            steps_taken=steps_taken,
            artifacts=artifacts,
            pending_items=pending_items,
        )

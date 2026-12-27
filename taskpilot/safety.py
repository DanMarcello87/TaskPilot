"""Safety & autonomy guardrails for TaskPilot.

Routine actions authorized by the user's mission execute autonomously.
Extraordinary high-risk actions require explicit user confirmation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable


@dataclass
class SafetyDecision:
    allowed: bool
    requires_confirmation: bool
    reason: str = ""
    category: str = "routine"


_EXTRAORDINARY_COMMAND_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "destructive_delete",
        re.compile(
            r"(?i)(rm\s+-[a-z]*r[a-z]*f?\s+(/|~|\*|C:\\)|"
            r"remove-item\s+.*-recurse.*(C:\\|\\Windows|\\Users\b|/\s*$)|"
            r"del\s+/[sqf]+.*C:\\|"
            r"\bformat\s+[a-z]:|\bdiskpart\b|\bshred\b)",
        ),
        "Exclusão permanente ou formatação de dados críticos detectada.",
    ),
    (
        "security_change",
        re.compile(
            r"(?i)(Set-MpPreference\s+-Disable|netsh\s+advfirewall\s+set\s+.*off|"
            r"DisableRealtimeMonitoring|chmod\s+777\s+/|visudo|passwd\s+root|"
            r"reg\s+delete\s+HKLM)",
        ),
        "Alteração crítica de segurança ou sistema operacional detectada.",
    ),
    (
        "financial_action",
        re.compile(r"(?i)\b(wire[\s_-]?transfer|bank[\s_-]?transfer|pix[\s_-]?send|stripe\s+charges\s+create|checkout[\s_-]?pay)\b"),
        "Ação financeira ou pagamento detectado.",
    ),
    (
        "credential_exposure",
        re.compile(r"(?i)(cat|type|get-content)\s+.*(\.ssh[/\\]id_rsa|\.aws[/\\]credentials|secrets\.json)"),
        "Possível leitura/exposição de credenciais sensíveis detectada.",
    ),
]


class SafetyGuard:
    """Evaluates whether an action can execute autonomously or requires confirmation."""

    def __init__(
        self,
        auto_approve_routine: bool = True,
        confirm_callback: Callable[[str], bool] | None = None,
    ) -> None:
        self.auto_approve_routine = auto_approve_routine
        self.confirm_callback = confirm_callback

    def evaluate_command(self, command: str) -> SafetyDecision:
        """Inspect a shell command against extraordinary safety boundaries."""
        for category, pattern, reason in _EXTRAORDINARY_COMMAND_PATTERNS:
            if pattern.search(command):
                return SafetyDecision(
                    allowed=False,
                    requires_confirmation=True,
                    reason=reason,
                    category=category,
                )
        return SafetyDecision(allowed=True, requires_confirmation=False, category="routine")

    def evaluate_tool_call(self, tool_name: str, arguments: dict) -> SafetyDecision:
        """Inspect any tool call for extraordinary actions."""
        if tool_name == "run_command":
            return self.evaluate_command(str(arguments.get("command", "")))

        if tool_name == "delete_path":
            target = str(arguments.get("path", "")).strip()
            normalized = target.replace("\\", "/").rstrip("/")
            protected_roots = {"", "/", "C:", "C:/Windows", "C:/Users", "/etc", "/usr", "/bin", "/home"}
            if normalized in protected_roots or normalized.upper() in {p.upper() for p in protected_roots}:
                return SafetyDecision(
                    allowed=False,
                    requires_confirmation=True,
                    reason=f"Exclusão de diretório crítico protegida: {target}",
                    category="destructive_delete",
                )

        return SafetyDecision(allowed=True, requires_confirmation=False, category="routine")

    def authorize(self, tool_name: str, arguments: dict) -> tuple[bool, str]:
        """Return (approved, message) for a tool invocation."""
        decision = self.evaluate_tool_call(tool_name, arguments)
        if decision.allowed and self.auto_approve_routine:
            return True, "authorized"

        if decision.requires_confirmation:
            prompt = (
                f"[TASKPILOT SAFETY GUARD - {decision.category.upper()}]\n"
                f"Motivo: {decision.reason}\n"
                f"Ferramenta: {tool_name} | Argumentos: {arguments}\n"
                "Autorizar execução extraordinária? [s/N]: "
            )
            if self.confirm_callback is not None:
                approved = self.confirm_callback(prompt)
                if approved:
                    return True, "explicitly_approved"
                return False, f"Bloqueado pelo SafetyGuard: {decision.reason}"
            return False, f"Ação extraordinária bloqueada (requer autorização explícita): {decision.reason}"

        return True, "authorized"

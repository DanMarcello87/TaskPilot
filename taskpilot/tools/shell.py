"""Shell / Terminal execution tool for TaskPilot."""

from __future__ import annotations

import platform
import subprocess
from pathlib import Path

from .base import Tool, ToolResult


def make_shell_tools(workspace: Path, default_timeout: int = 60) -> list[Tool]:
    ws = Path(workspace).resolve()

    def run_command(command: str, cwd: str | None = None, timeout: int | None = None) -> ToolResult:
        work_dir = Path(cwd).resolve() if cwd else ws
        effective_timeout = timeout or default_timeout

        if platform.system().lower() == "windows":
            cmd_args = ["powershell", "-NoProfile", "-NonInteractive", "-Command", command]
        else:
            cmd_args = ["/bin/bash", "-lc", command]

        try:
            completed = subprocess.run(
                cmd_args,
                cwd=str(work_dir),
                capture_output=True,
                text=True,
                timeout=effective_timeout,
            )
        except subprocess.TimeoutExpired:
            return ToolResult(
                success=False,
                output="",
                error=f"Comando excedeu o tempo limite de {effective_timeout}s: {command}",
            )
        except Exception as exc:
            return ToolResult(success=False, output="", error=f"Falha ao executar comando: {exc}")

        stdout = (completed.stdout or "").strip()
        stderr = (completed.stderr or "").strip()
        combined = stdout
        if stderr:
            combined = f"{stdout}\n[STDERR]\n{stderr}".strip()
        if len(combined) > 12000:
            combined = combined[:12000] + "\n...[saída truncada]..."

        return ToolResult(
            success=completed.returncode == 0,
            output=combined or f"(comando finalizado com código {completed.returncode})",
            error="" if completed.returncode == 0 else f"Código de saída: {completed.returncode}",
        )

    return [
        Tool(
            name="run_command",
            description="Executa um comando no terminal do sistema operacional (PowerShell no Windows, Bash no Linux/macOS).",
            parameters={
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Comando a ser executado."},
                    "cwd": {"type": "string", "description": "Diretório de trabalho opcional."},
                    "timeout": {"type": "integer", "description": "Tempo limite em segundos."},
                },
                "required": ["command"],
            },
            handler=run_command,
        )
    ]

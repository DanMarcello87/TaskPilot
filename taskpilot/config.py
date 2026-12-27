"""Configuration loader for TaskPilot."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def load_dotenv(env_path: Path) -> None:
    """Load key=value pairs from a .env file into os.environ if not already set."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass
class TaskPilotConfig:
    """Runtime settings for the TaskPilot autonomous agent."""

    provider: str = "openai"
    model: str = "gpt-4o"
    api_key: str = ""
    base_url: str = ""
    workspace: Path = Path(".")
    max_steps: int = 25
    command_timeout: int = 60
    auto_approve_routine: bool = True
    temperature: float = 0.2

    @classmethod
    def from_env(cls, workspace: str | Path | None = None) -> "TaskPilotConfig":
        """Build configuration from .env and environment variables."""
        ws = Path(workspace).resolve() if workspace else Path(
            os.getenv("TASKPILOT_WORKSPACE", ".")
        ).resolve()
        load_dotenv(ws / ".env")

        provider = os.getenv("TASKPILOT_PROVIDER", "openai").strip().lower()
        default_models = {
            "openai": "gpt-4o",
            "openai-compatible": "gpt-4o",
            "anthropic": "claude-3-7-sonnet-latest",
            "gemini": "gemini-flash-latest",
            "ollama": "llama3.1",
        }
        model = os.getenv("TASKPILOT_MODEL", "").strip() or default_models.get(provider, "gpt-4o")

        api_key = ""
        if provider in ("openai", "openai-compatible"):
            api_key = os.getenv("OPENAI_API_KEY", "").strip()
        elif provider == "anthropic":
            api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        elif provider == "gemini":
            api_key = os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip()
        elif provider == "ollama":
            api_key = os.getenv("OLLAMA_API_KEY", "").strip()

        base_url = os.getenv("TASKPILOT_BASE_URL", "").strip()
        max_steps = int(os.getenv("TASKPILOT_MAX_STEPS", "25"))
        command_timeout = int(os.getenv("TASKPILOT_COMMAND_TIMEOUT", "60"))
        auto_approve = os.getenv("TASKPILOT_AUTO_APPROVE_ROUTINE", "true").strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )

        return cls(
            provider=provider,
            model=model,
            api_key=api_key,
            base_url=base_url,
            workspace=ws,
            max_steps=max_steps,
            command_timeout=command_timeout,
            auto_approve_routine=auto_approve,
        )

"""Operational memory manager with automatic secret redaction."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

MEMORY_FILES = {
    "rules": "TASKPILOT_RULES.md",
    "memory": "TASKPILOT_MEMORY.md",
    "history": "TASKPILOT_HISTORY.md",
    "projects": "TASKPILOT_PROJECTS.md",
}

DEFAULT_TEMPLATES = {
    "rules": "# TASKPILOT_RULES.md — Regras Permanentes\n\n- Nunca armazene senhas ou credenciais em texto puro.\n- Verifique sempre o resultado real antes de declarar conclusão.\n",
    "memory": "# TASKPILOT_MEMORY.md — Memória Operacional\n\n",
    "history": "# TASKPILOT_HISTORY.md — Histórico de Atividades\n\n",
    "projects": "# TASKPILOT_PROJECTS.md — Projetos em Andamento\n\n",
}

# Patterns for redacting sensitive credentials before persisting to memory files
_SECRET_PATTERNS = [
    (re.compile(r"(?i)(api[_-]?key|secret|token|password|passwd|pwd)\s*([:=])\s*['\"]?([^\s'\",;]{6,})['\"]?"), r"\1\2[REDACTED]"),
    (re.compile(r"\b(sk-[A-Za-z0-9_-]{16,})\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\b(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\b(AIza[0-9A-Za-z\-_]{25,})\b"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"\b(Bearer\s+[A-Za-z0-9\-._~+/]+=*)\b", re.IGNORECASE), "Bearer [REDACTED]"),
]


def redact_secrets(text: str) -> str:
    """Remove plain-text passwords, API keys, and tokens from text."""
    sanitized = text
    for pattern, replacement in _SECRET_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


class OperationalMemory:
    """Manages TaskPilot's persistent markdown memory files."""

    def __init__(self, workspace: Path) -> None:
        self.workspace = Path(workspace).resolve()

    def path_for(self, key: str) -> Path:
        if key not in MEMORY_FILES:
            raise ValueError(f"Unknown memory key '{key}'. Expected one of: {', '.join(MEMORY_FILES)}")
        return self.workspace / MEMORY_FILES[key]

    def ensure_initialized(self) -> list[Path]:
        """Create any missing memory files with their default templates."""
        created: list[Path] = []
        self.workspace.mkdir(parents=True, exist_ok=True)
        for key, template in DEFAULT_TEMPLATES.items():
            path = self.path_for(key)
            if not path.exists():
                path.write_text(template, encoding="utf-8")
                created.append(path)
        return created

    def read(self, key: str) -> str:
        path = self.path_for(key)
        if not path.is_file():
            return ""
        return path.read_text(encoding="utf-8")

    def append(self, key: str, entry: str, timestamp: bool = True) -> Path:
        """Append a sanitized entry to a memory file."""
        self.ensure_initialized()
        path = self.path_for(key)
        safe_entry = redact_secrets(entry.strip())
        if timestamp:
            now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            line = f"\n- **[{now}]** {safe_entry}\n"
        else:
            line = f"\n{safe_entry}\n"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line)
        return path

    def record_mission(self, mission: str, status: str, summary: str) -> Path:
        """Record a completed or failed mission into TASKPILOT_HISTORY.md."""
        entry = f"Missão: `{mission}` | Status: **{status}** | Resumo: {summary}"
        return self.append("history", entry, timestamp=True)

    def build_context(self, max_chars_per_file: int = 2500) -> str:
        """Return a condensed snapshot of all operational memory files for the prompt."""
        blocks: list[str] = []
        for key, filename in MEMORY_FILES.items():
            content = self.read(key).strip()
            if not content:
                continue
            if len(content) > max_chars_per_file:
                content = content[-max_chars_per_file:]
                content = "...(truncado)...\n" + content
            blocks.append(f"### {filename}\n{content}")
        return "\n\n".join(blocks)

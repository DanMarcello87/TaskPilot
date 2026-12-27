"""Tests for operational memory and secret redaction."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from taskpilot.memory import MEMORY_FILES, OperationalMemory, redact_secrets


class TestOperationalMemory(unittest.TestCase):
    def test_redact_secrets_masks_credentials(self) -> None:
        raw = (
            "api_key=sk-1234567890abcdef1234567890 "
            "password=SuperSecretPass99 "
            "token=ghp_1234567890abcdefghij123456 "
            "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig"
        )
        redacted = redact_secrets(raw)
        self.assertNotIn("SuperSecretPass99", redacted)
        self.assertNotIn("sk-1234567890abcdef1234567890", redacted)
        self.assertNotIn("ghp_1234567890abcdefghij123456", redacted)
        self.assertNotIn("eyJhbGciOiJIUzI1NiJ9", redacted)
        self.assertIn("[REDACTED", redacted)

    def test_initialize_append_and_context(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mem = OperationalMemory(Path(tmp))
            created = mem.ensure_initialized()
            self.assertEqual(len(created), len(MEMORY_FILES))
            for filename in MEMORY_FILES.values():
                self.assertTrue((Path(tmp) / filename).is_file())

            mem.append("memory", "Decisão: usar Python 3.12 com api_key=sk-secret1234567890123456")
            content = mem.read("memory")
            self.assertIn("Decisão: usar Python 3.12", content)
            self.assertNotIn("sk-secret1234567890123456", content)

            mem.record_mission("Criar relatório", "CONCLUÍDA", "Relatório salvo com sucesso")
            history = mem.read("history")
            self.assertIn("Criar relatório", history)
            self.assertIn("CONCLUÍDA", history)

            ctx = mem.build_context()
            self.assertIn("TASKPILOT_RULES.md", ctx)
            self.assertIn("TASKPILOT_HISTORY.md", ctx)


if __name__ == "__main__":
    unittest.main()

"""Tests for filesystem, shell, and document tools."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from taskpilot.memory import OperationalMemory
from taskpilot.tools import build_default_registry


class TestTools(unittest.TestCase):
    def test_filesystem_and_document_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            mem = OperationalMemory(ws)
            registry = build_default_registry(ws, mem)

            res_write = registry.execute("write_file", {"path": "notes/hello.txt", "content": "Olá TaskPilot"})
            self.assertTrue(res_write.success)

            res_read = registry.execute("read_file", {"path": "notes/hello.txt"})
            self.assertTrue(res_read.success)
            self.assertEqual(res_read.output, "Olá TaskPilot")

            res_edit = registry.execute(
                "edit_file",
                {"path": "notes/hello.txt", "target_text": "TaskPilot", "replacement": "Mundo"},
            )
            self.assertTrue(res_edit.success)
            self.assertEqual(registry.execute("read_file", {"path": "notes/hello.txt"}).output, "Olá Mundo")

            res_csv = registry.execute(
                "create_document",
                {"path": "data/report.csv", "rows": [["Item", "Qtd"], ["A", "10"]]},
            )
            self.assertTrue(res_csv.success)
            self.assertIn("Item,Qtd", registry.execute("read_document", {"path": "data/report.csv"}).output)

            res_search = registry.execute("search_files", {"pattern": "*.csv"})
            self.assertTrue(res_search.success)
            self.assertIn("report.csv", res_search.output)

    def test_shell_tool_executes_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            mem = OperationalMemory(ws)
            registry = build_default_registry(ws, mem)
            res = registry.execute("run_command", {"command": "python -c \"print('TASKPILOT_OK')\""})
            self.assertTrue(res.success, res.error)
            self.assertIn("TASKPILOT_OK", res.output)


if __name__ == "__main__":
    unittest.main()

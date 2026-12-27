"""Tests for SafetyGuard autonomy and extraordinary action boundaries."""

from __future__ import annotations

import unittest

from taskpilot.safety import SafetyGuard


class TestSafetyGuard(unittest.TestCase):
    def test_routine_commands_are_auto_approved(self) -> None:
        guard = SafetyGuard(auto_approve_routine=True)
        for cmd in [
            "python --version",
            "git status",
            "mkdir demo_folder",
            "python -m unittest discover -s tests",
        ]:
            approved, _ = guard.authorize("run_command", {"command": cmd})
            self.assertTrue(approved, f"Expected routine command to be approved: {cmd}")

    def test_extraordinary_commands_require_confirmation(self) -> None:
        guard = SafetyGuard(auto_approve_routine=True, confirm_callback=None)
        dangerous_cmds = [
            "rm -rf /",
            "Remove-Item -Recurse -Force C:\\Windows",
            "Set-MpPreference -DisableRealtimeMonitoring $true",
            "cat ~/.ssh/id_rsa",
        ]
        for cmd in dangerous_cmds:
            approved, msg = guard.authorize("run_command", {"command": cmd})
            self.assertFalse(approved, f"Expected dangerous command to be blocked: {cmd}")
            self.assertIn("bloqueada", msg.lower())

    def test_extraordinary_command_can_be_explicitly_approved(self) -> None:
        guard = SafetyGuard(auto_approve_routine=True, confirm_callback=lambda _prompt: True)
        approved, status = guard.authorize("run_command", {"command": "rm -rf /"})
        self.assertTrue(approved)
        self.assertEqual(status, "explicitly_approved")

    def test_protected_root_delete_path_blocked(self) -> None:
        guard = SafetyGuard(auto_approve_routine=True)
        approved, _ = guard.authorize("delete_path", {"path": "C:\\Windows"})
        self.assertFalse(approved)


if __name__ == "__main__":
    unittest.main()

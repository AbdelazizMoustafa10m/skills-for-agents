"""Focused wrapper checks; no model calls or credentials required."""

import argparse
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("sol", Path(__file__).with_name("sol.py"))
sol = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sol)
SESSION = "00000000-0000-4000-8000-000000000001"


def events(*items):
    return "\n".join(json.dumps(item) for item in items)


def completed_stream():
    return events(
        {"type": "thread.started", "thread_id": SESSION},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "Evidence: Grüße."}},
        {"type": "turn.completed", "usage": {"input_tokens": 100, "output_tokens": 10}},
    )


class SolTests(unittest.TestCase):
    def test_new_and_resumed_calls_pin_fast_model_and_permissions(self):
        for resume_id in (None, SESSION):
            with self.subTest(resume_id=resume_id):
                args = argparse.Namespace(cd=Path("work space"), resume_id=resume_id, effort="high", web=True)
                command = sol.command_args(args, Path("answer.txt"))
                configs = [command[index + 1] for index, value in enumerate(command) if value == "--config"]
                self.assertIn("service_tier=fast", configs)
                self.assertIn("model_reasoning_effort=high", configs)
                self.assertIn("approval_policy=never", configs)
                self.assertIn("web_search=live", configs)
                self.assertEqual(command[command.index("--model") + 1], "gpt-6.1-sol")
                self.assertEqual(command[command.index("--sandbox") + 1], "read-only")
                self.assertEqual(command[command.index("--enable") + 1], "fast_mode")
                self.assertEqual(command[command.index("--disable") + 1], "multi_agent")
                self.assertEqual(command[-1], "-")
                if resume_id:
                    self.assertLess(command.index("--sandbox"), command.index("resume"))
                    self.assertLess(command.index("--cd"), command.index("resume"))

    def test_completed_answer_and_usage_with_event_fallback(self):
        for capture, expected in (("Captured answer", "Captured answer"), ("", "Evidence: Grüße.")):
            with self.subTest(capture=capture):
                result = sol.read_result(completed_stream(), capture, SESSION)
                self.assertEqual(result["answer"], expected)
                self.assertEqual(result["session_id"], SESSION)
                self.assertEqual(result["usage"]["input_tokens"], 100)

    def test_partial_failed_and_mismatched_runs_cannot_be_success(self):
        incomplete = events({"type": "thread.started", "thread_id": SESSION})
        cases = [
            (incomplete, "Partial answer", None),
            (completed_stream() + '\n{"type":"turn.failed","error":{"message":"denied"}}', "Answer", None),
            (completed_stream(), "Answer", "00000000-0000-4000-8000-000000000002"),
            (events({"type": "turn.completed"}), "", None),
            (events({"type": "turn.completed"}), "Answer", None),
            ("not-json", "Answer", None),
        ]
        for stdout, answer, resume_id in cases:
            with self.subTest(stdout=stdout, resume_id=resume_id), self.assertRaises(ValueError):
                sol.read_result(stdout, answer, resume_id)

    def test_stdin_preserves_unicode_and_shell_characters(self):
        with tempfile.TemporaryDirectory(prefix="sol-test-") as folder:
            root = Path(folder)
            prompt = root / "task [1].txt"
            context = root / "evidence.txt"
            prompt.write_text('Analyze Grüße 日本語\n`echo no` $(no) "quotes" & %PATH%', encoding="utf-8-sig")
            context.write_text("Evidence only.", encoding="utf-8")
            argv = ["sol.py", "--prompt-file", str(prompt), "--context-file", str(context), "--cd", folder]
            process = subprocess.CompletedProcess(["codex"], 0, completed_stream())
            output = io.StringIO()
            with patch("sys.argv", argv), patch.object(sol, "codex_command", return_value=["codex"]), \
                 patch.object(sol.subprocess, "run", return_value=process) as run, contextlib.redirect_stdout(output):
                self.assertEqual(sol.main(), 0)
            kwargs = run.call_args.kwargs
            self.assertEqual(kwargs["input"], prompt.read_text(encoding="utf-8-sig") + "\n\n--- SUPPORTING EVIDENCE ---\nEvidence only.")
            self.assertFalse(kwargs.get("shell", False))
            self.assertNotIn("Grüße", " ".join(run.call_args.args[0]))
            result = json.loads(output.getvalue())
            self.assertEqual(result["requested_service_tier"], "fast")
            self.assertEqual(result["effort"], "medium")
            self.assertIn("web_search=disabled", run.call_args.args[0])

    def test_cli_failure_preserves_exit_and_emits_no_success(self):
        with tempfile.TemporaryDirectory(prefix="sol-test-") as folder:
            prompt = Path(folder) / "task.txt"
            prompt.write_text("Task", encoding="utf-8")
            argv = ["sol.py", "--prompt-file", str(prompt), "--cd", folder]
            output, errors = io.StringIO(), io.StringIO()
            process = subprocess.CompletedProcess(["codex"], 17, '{"type":"turn.failed","error":"denied"}')
            with patch("sys.argv", argv), patch.object(sol, "codex_command", return_value=["codex"]), \
                 patch.object(sol.subprocess, "run", return_value=process), \
                 contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                self.assertEqual(sol.main(), 17)
            self.assertEqual(output.getvalue(), "")
            self.assertIn("denied", errors.getvalue())


if __name__ == "__main__":
    unittest.main()

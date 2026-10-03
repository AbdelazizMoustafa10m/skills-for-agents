#!/usr/bin/env python3
"""Run a read-only GPT-6.1 Sol task through Codex CLI with Fast mode requested."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from uuid import UUID


MODEL = "gpt-6.1-sol"


def codex_command() -> list[str]:
    executable = shutil.which("codex")
    if not executable:
        raise FileNotFoundError("Codex CLI is not on PATH. Run codex --version to check the installation.")
    if os.name == "nt" and Path(executable).suffix.lower() in {".cmd", ".bat"}:
        # Invoke npm's JS entrypoint directly so cmd.exe never reparses paths.
        launcher = Path(executable).parent / "node_modules/@openai/codex/bin/codex.js"
        local_node = Path(executable).parent / "node.exe"
        node = str(local_node) if local_node.is_file() else shutil.which("node")
        if not launcher.is_file() or not node:
            raise FileNotFoundError("Cannot resolve the Codex npm launcher. Put a native codex.exe on PATH.")
        return [node, str(launcher)]
    return [executable]


def command_args(args: argparse.Namespace, output_file: Path) -> list[str]:
    # exec-level flags must precede resume; settings are reapplied on every turn.
    command = ["exec", "--sandbox", "read-only", "--cd", str(args.cd)]
    if args.resume_id:
        command += ["resume", args.resume_id]
    command += [
        "--model", MODEL,
        "--config", "service_tier=fast",
        "--enable", "fast_mode",
        "--config", f"model_reasoning_effort={args.effort}",
        "--config", "approval_policy=never",
        "--config", f"web_search={'live' if args.web else 'disabled'}",
        "--disable", "multi_agent",
        "--json", "--skip-git-repo-check",
        "--output-last-message", str(output_file),
        "-",
    ]
    return command


def read_result(stdout: str, final_answer: str, resume_id: str | None) -> dict[str, object]:
    session_id = None
    completed = False
    usage = None
    message = ""
    for line in stdout.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError("Codex emitted invalid JSONL; no result accepted.") from error
        if not isinstance(event, dict):
            raise ValueError("Codex emitted a non-object event; no result accepted.")
        kind = event.get("type")
        if kind == "thread.started":
            session_id = event.get("thread_id")
        elif kind == "turn.failed":
            raise ValueError(f"Codex turn failed: {event.get('error')}")
        elif kind == "turn.completed":
            completed = True
            usage = event.get("usage")
        elif kind == "item.completed":
            item = event.get("item") or {}
            if item.get("type") == "agent_message":
                message = item.get("text") or ""
    answer = final_answer.strip() or message.strip()
    if not completed or not answer:
        raise ValueError("Codex did not return both turn.completed and a final answer; no result accepted.")
    if not isinstance(session_id, str) or not session_id:
        raise ValueError("Codex did not return a session ID; no result accepted.")
    if resume_id and session_id != resume_id:
        raise ValueError(f"Resume returned a different session ID: {session_id}; no result accepted.")
    return {"session_id": session_id, "usage": usage, "answer": answer}


def session_uuid(value: str) -> str:
    try:
        return str(UUID(value))
    except ValueError as error:
        raise argparse.ArgumentTypeError("Use the explicit session_id UUID from the previous result.") from error


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt-file", required=True, type=Path, help="UTF-8 task brief")
    parser.add_argument("--context-file", type=Path, help="Optional UTF-8 supporting evidence")
    parser.add_argument("--cd", required=True, type=Path, help="Worker's working directory")
    parser.add_argument("--effort", choices=("low", "medium", "high", "xhigh", "max"), default="medium")
    parser.add_argument("--web", action="store_true", help="Enable native live web search")
    parser.add_argument("--resume-id", type=session_uuid, help="Resume this task's explicit session UUID")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        args.cd = args.cd.resolve(strict=True)
        if not args.cd.is_dir():
            raise ValueError(f"Working directory is not a directory: {args.cd}")
        prompt = args.prompt_file.read_text(encoding="utf-8-sig")
        if not prompt.strip():
            raise ValueError("The prompt file is empty.")
        if args.context_file:
            prompt += "\n\n--- SUPPORTING EVIDENCE ---\n" + args.context_file.read_text(encoding="utf-8-sig")
        executable = codex_command()
        with tempfile.TemporaryDirectory(prefix="codex-sol-") as capture_dir:
            answer_file = Path(capture_dir) / "answer.txt"
            # stderr is inherited: CLI diagnostics remain visible separately from JSON output.
            process = subprocess.run(
                executable + command_args(args, answer_file),
                input=prompt,
                stdout=subprocess.PIPE,
                encoding="utf-8",
                cwd=args.cd,
                check=False,
            )
            if process.returncode:
                print(f"codex exec failed (exit {process.returncode}).", file=sys.stderr)
                # JSONL may contain the only diagnostic for an API or turn failure.
                print(process.stdout, file=sys.stderr, end="")
                return process.returncode if process.returncode > 0 else 1
            answer = answer_file.read_text(encoding="utf-8-sig") if answer_file.exists() else ""
            result = read_result(process.stdout, answer, args.resume_id)
        result.update(model=MODEL, effort=args.effort, requested_service_tier="fast")
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, UnicodeError, ValueError) as error:
        print(f"Sol worker failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())

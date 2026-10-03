#!/usr/bin/env bash
# Dispatch an implementation task to OpenAI Codex headlessly and return its report.
#
# Wrapper around `codex exec`. Workspace-write shell sandbox; external tools
# retain their own permissions and network policy is inherited unless enabled.
# Prompt fed via stdin (no argv quoting traps), final message captured cleanly,
# and the Codex session id printed last so the caller can resume the session
# for fix rounds or the next step of a plan.
#
# Prints to stdout:
#   <Codex's final report>
#   __CODEX_SESSION__:<session-id>   (last line; empty if it could not be parsed)
#
# Exit status:
#   0  completed turn with a non-empty report (a missing or mismatched session
#      id is reported on stderr; the report is still printed). The wrapper does
#      not validate the report against --output-schema; the caller does.
#   2  usage error (bad flag, missing file or directory)
#   3  codex exited 0 but the turn did not complete or no report was captured
#   *  any other nonzero status is codex's own exit status
# Every failure prints codex's stderr and any error events on stderr. A failed
# run may still have edited files: inspect the working tree before retrying.
#
# Usage:
#   codex_implement.sh --prompt-file P [--context-file C] [--cd DIR]
#                      [--effort low|medium|high|xhigh|max|ultra] [--model M]
#                      [--resume-id ID] [--allow-network] [--output-schema FILE]
#   (--prompt "text" and --context "text" also accepted; --help prints this)
set -euo pipefail

# MODEL and EFFORT are the canonical defaults; SKILL.md / references only
# describe them. xhigh is the workhorse setting: deep enough for edge cases
# without max-tier latency on every dispatch; ultra adds automatic subagent
# delegation and is opt-in only.
PROMPT="" PROMPT_FILE="" CONTEXT="" CONTEXT_FILE=""
CD="$(pwd)" EFFORT="xhigh" MODEL="gpt-6-astra" RESUME_ID="" OUTPUT_SCHEMA=""
ALLOW_NETWORK=false

usage() { sed -n '2,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \{0,1\}//'; }
need() { [ "$1" -ge 2 ] || { echo "Missing value for $2" >&2; exit 2; }; }

while [ $# -gt 0 ]; do
  case "$1" in
    --prompt)       need $# "$1"; PROMPT="$2"; shift 2;;
    --prompt-file)  need $# "$1"; PROMPT_FILE="$2"; shift 2;;
    --context)      need $# "$1"; CONTEXT="$2"; shift 2;;
    --context-file) need $# "$1"; CONTEXT_FILE="$2"; shift 2;;
    --cd)           need $# "$1"; CD="$2"; shift 2;;
    --effort)       need $# "$1"; EFFORT="$2"; shift 2;;
    --model)        need $# "$1"; MODEL="$2"; shift 2;;
    --resume-id)    need $# "$1"; RESUME_ID="$2"; shift 2;;
    --allow-network) ALLOW_NETWORK=true; shift;;
    --output-schema) need $# "$1"; OUTPUT_SCHEMA="$2"; shift 2;;
    -h|--help)      usage; exit 0;;
    *) echo "Unknown arg: $1 (see --help)" >&2; exit 2;;
  esac
done

case "$EFFORT" in
  low|medium|high|xhigh|max|ultra) ;;
  *) echo "Invalid effort: $EFFORT (expected low, medium, high, xhigh, max, or ultra)" >&2; exit 2;;
esac

if [ -n "$PROMPT_FILE" ]; then
  [ -f "$PROMPT_FILE" ] || { echo "Prompt file not found: $PROMPT_FILE" >&2; exit 2; }
  PROMPT="$(cat "$PROMPT_FILE")"
fi
[ -n "$PROMPT" ] || { echo "Provide --prompt or --prompt-file." >&2; exit 2; }
if [ -n "$CONTEXT_FILE" ]; then
  [ -f "$CONTEXT_FILE" ] || { echo "Context file not found: $CONTEXT_FILE" >&2; exit 2; }
  CONTEXT="$(cat "$CONTEXT_FILE")"
fi
[ -d "$CD" ] || { echo "Working directory not found: $CD" >&2; exit 2; }
CD="$(cd "$CD" && pwd)"
if [ -n "$OUTPUT_SCHEMA" ]; then
  [ -f "$OUTPUT_SCHEMA" ] || { echo "Output schema not found: $OUTPUT_SCHEMA" >&2; exit 2; }
  case "$OUTPUT_SCHEMA" in /*) ;; *) OUTPUT_SCHEMA="$(pwd)/$OUTPUT_SCHEMA";; esac
fi

# All scratch files live in one directory that is removed on every exit path.
WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/codex-implement.XXXXXX")"
trap 'rm -rf "$WORK_DIR"' EXIT
trap 'exit 129' HUP; trap 'exit 130' INT; trap 'exit 143' TERM
PAYLOAD_FILE="$WORK_DIR/payload" OUT_FILE="$WORK_DIR/answer"
EVENTS_FILE="$WORK_DIR/events.jsonl" ERR_FILE="$WORK_DIR/stderr"

{
  printf '%s' "$PROMPT"
  [ -z "$CONTEXT" ] || printf '\n\n--- CONTEXT (plan / spec / supporting material) ---\n%s' "$CONTEXT"
} >"$PAYLOAD_FILE"

# Build argument list. On resume, -s/-C are accepted only BEFORE the `resume`
# subcommand (after it they are rejected) and re-apply the sandbox mode and
# working root to the resumed thread (verified on codex-cli 0.153.4).
# cd keeps git and relative paths anchored to the project as well.
cd "$CD"
if [ -n "$RESUME_ID" ]; then
  args=(exec -s workspace-write -C "$CD" resume "$RESUME_ID" --json --skip-git-repo-check)
else
  args=(exec --json -s workspace-write --skip-git-repo-check -C "$CD")
fi
args+=(-c "model_reasoning_effort=$EFFORT" -o "$OUT_FILE")
# Add a network-access override only when requested; otherwise inherit config.
if $ALLOW_NETWORK; then args+=(-c "sandbox_workspace_write.network_access=true"); fi
[ -n "$MODEL" ] && args+=(-m "$MODEL")
[ -n "$OUTPUT_SCHEMA" ] && args+=(--output-schema "$OUTPUT_SCHEMA")
args+=(-)   # read prompt from stdin

CODE=0
codex "${args[@]}" <"$PAYLOAD_FILE" >"$EVENTS_FILE" 2>"$ERR_FILE" || CODE=$?

# --- JSONL parsing ----------------------------------------------------------
# Each stdout line is parsed as JSON on its own; lines that are not JSON
# objects (warnings, progress) are skipped instead of aborting the script.
# Parser order: jq, then Python, then a text match (session/completion only).
PARSER=none
if command -v jq >/dev/null 2>&1; then
  PARSER=jq
elif PY="$(command -v python3 || command -v python)"; then
  PARSER=python
fi

JQ_DEFS='def events: split("\n")[] | fromjson? | objects;'
PY_PARSER='
import json, sys
field, path = sys.argv[1], sys.argv[2]
session, message, completed, errors = "", "", False, []
with open(path, "rb") as fh:
    for raw in fh:
        try:
            e = json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        t = e.get("type")
        if t == "thread.started" and not session:
            th = e.get("thread")
            sid = e.get("thread_id") or (th.get("id") if isinstance(th, dict) else None)
            session = sid if isinstance(sid, str) else ""
        elif t == "turn.completed":
            completed = True
        elif t == "item.completed":
            it = e.get("item")
            if isinstance(it, dict) and (it.get("type") or it.get("item_type")) == "agent_message":
                txt = it.get("text") or it.get("content")
                if isinstance(txt, str) and txt:
                    message = txt
        elif t in ("error", "turn.failed"):
            src = e if t == "error" else e.get("error")
            msg = src.get("message") if isinstance(src, dict) else None
            if isinstance(msg, str) and msg:
                errors.append(msg)
out = {"session": session, "message": message,
       "completed": "true" if completed else "false",
       "errors": "\n".join(errors)}[field]
sys.stdout.buffer.write(out.encode("utf-8"))
'

# parse FIELD -> prints session | message | completed (true/false) | errors
parse() {
  case "$PARSER" in
    jq)
      case "$1" in
        session)   jq -rRs "$JQ_DEFS"'[events | select(.type=="thread.started") | (.thread_id // (.thread | objects | .id)) | strings] | first // ""' "$EVENTS_FILE";;
        message)   jq -rRs "$JQ_DEFS"'[events | select(.type=="item.completed") | .item | objects | select((.type // .item_type)=="agent_message") | (.text // .content) | strings | select(length > 0)] | last // ""' "$EVENTS_FILE";;
        completed) jq -rRs "$JQ_DEFS"'any(events; .type=="turn.completed")' "$EVENTS_FILE";;
        errors)    jq -rRs "$JQ_DEFS"'[events | if .type=="error" then .message elif .type=="turn.failed" then (.error | objects | .message) else empty end | strings] | join("\n")' "$EVENTS_FILE";;
      esac;;
    python) "$PY" -c "$PY_PARSER" "$1" "$EVENTS_FILE";;
    none)
      case "$1" in
        session)   grep -E '"type"[[:space:]]*:[[:space:]]*"thread\.started"' "$EVENTS_FILE" \
                     | grep -o '"thread_id"[[:space:]]*:[[:space:]]*"[^"]*"' | head -n1 \
                     | sed 's/.*:[[:space:]]*"//; s/"$//' || true;;
        completed) if grep -Eq '"type"[[:space:]]*:[[:space:]]*"turn\.completed"' "$EVENTS_FILE"; then echo true; else echo false; fi;;
        *)         ;;  # message/errors need a JSON parser; the -o capture covers the answer
      esac;;
  esac
}

# Diagnostics for every wrapper-reported failure: codex stderr + error events.
diagnostics() {
  local errs
  errs="$(parse errors 2>/dev/null)" || errs=""
  if [ -n "$errs" ]; then printf 'codex error events:\n%s\n' "$errs" >&2; fi
  if [ -s "$ERR_FILE" ]; then
    echo "codex stderr:" >&2; cat "$ERR_FILE" >&2
  else
    echo "codex stderr: (empty)" >&2
  fi
}

if [ "$CODE" -ne 0 ]; then
  echo "codex exec failed (exit $CODE). The run may have edited files; inspect the working tree." >&2
  diagnostics
  exit "$CODE"
fi

SESSION="$(parse session 2>/dev/null)" || SESSION=""
COMPLETED="$(parse completed 2>/dev/null)" || COMPLETED=false

# Final message: prefer the clean -o capture; fall back to the last
# agent_message in the event stream (its whole text).
MESSAGE=""
[ -s "$OUT_FILE" ] && MESSAGE="$(cat "$OUT_FILE")"
if [ -z "${MESSAGE//[[:space:]]/}" ]; then
  MESSAGE="$(parse message 2>/dev/null)" || MESSAGE=""
fi

# A zero exit without turn.completed is not a finished turn; refuse to pass it off.
if [ "$COMPLETED" != true ]; then
  echo "codex exec exited 0 without a turn.completed event (parser: $PARSER); treat this run as failed; it may have edited files." >&2
  diagnostics
  if [ -n "${MESSAGE//[[:space:]]/}" ]; then
    printf 'Captured text (not a completed report):\n%s\n' "$MESSAGE" >&2
  fi
  exit 3
fi

if [ -z "${MESSAGE//[[:space:]]/}" ]; then
  echo "codex exec completed but no final report was captured (parser: $PARSER)." >&2
  diagnostics
  echo "raw event stream:" >&2; cat "$EVENTS_FILE" >&2
  exit 3
fi

if [ -z "$SESSION" ]; then
  echo "warning: no session id found in the codex event stream; this report is complete but the session cannot be resumed." >&2
elif [ -n "$RESUME_ID" ] && [ "$SESSION" != "$RESUME_ID" ]; then
  echo "warning: resumed session $RESUME_ID but codex reported session $SESSION; do not rely on prior context." >&2
fi

printf '%s\n' "$MESSAGE"
printf '__CODEX_SESSION__:%s\n' "$SESSION"

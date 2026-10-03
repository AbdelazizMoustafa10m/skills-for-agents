# Codex implementation reference

Load this for invocation failures, configuration limits, or resume problems. Local help checked against codex-cli 0.153.4 on 2026-09-07. Parameter defaults live in the wrapper; run the Bash script with `--help` or use `Get-Help <script-path> -Full` for the complete interface.

## Start and resume

The wrappers pipe the ticket and optional context to `codex exec` through stdin, ending argv with `-`. Use absolute input and schema paths because the implementation wrapper changes into `--cd` (`-Cd`).

On resume, the wrappers place `-s workspace-write` and `-C <dir>` before `resume`. The installed CLI rejects these flags after it. Output schema, model, effort, JSON output, and output-file arguments are supplied for the new turn. Use the captured session ID rather than `--last`, and check the returned ID before relying on prior context.

Earlier local notes record one experiment where changing effort reduced cached input from 12,288 tokens to zero. That supports the stable-settings guidance in `SKILL.md`; it does not establish a universal cache or billing rule.

## Report contract

The wrapper captures the final text with `-o`, parses each stdout line as JSON on its own (skipping lines that are not JSON objects), reads `thread.started` for the session ID, and requires a successful exit plus `turn.completed`. These checks establish that a turn finished, not that the ticket was implemented correctly.

Pass the bundled `report.schema.json` on every dispatch and resume. After removing the final session trailer, parse and validate the JSON against that file. The wrapper forwards the schema to Codex but does not validate the returned report itself. Field definitions belong in the schema; acceptance and diff comparison belong in `SKILL.md`.

The Bash wrapper parses events with `jq`, or with Python when `jq` is absent. With neither, it falls back to a whitespace-tolerant text match for the session ID and completion event and can take the report only from the `-o` capture. Without an extracted report, the script exits 3 and prints Codex's stderr and the raw event stream. Every wrapper-detected failure prints Codex's stderr and any `error` or `turn.failed` event messages. Temporary files are removed on every exit path.

Failure paths have no session trailer. If a completed stream lacks a session ID, the wrapper prints the report with a blank trailer and warns on stderr; on resume it also warns when the returned ID differs from the requested one. A failed dispatch can leave edited or newly created files, so inspect the workspace against the saved baseline even when no report arrived. Preserve that evidence before retrying.

## Configuration boundaries

`workspace-write` restricts model-generated shell writes according to the working root and configured writable paths. It does not disable MCP, app, plugin, or browser actions. The wrapper also writes temporary capture files and Codex writes session state outside the task directory. Use a vetted configuration or external boundary when the task requires strict isolation. See [OpenAI's permissions documentation](https://learn.chatgpt.com/docs/permissions).

`--allow-network` (`-AllowNetwork`) adds `sandbox_workspace_write.network_access=true`. Without the switch, the script adds no network override; the loaded configuration decides whether shell network access is available. The underlying default is restricted, but omission is not an explicit denial. The switch does not control every external tool. Check the required access before dispatching a ticket that depends on downloads or services.

Approval handling, service tier, and external tools are inherited from user configuration. The script does not set an approval reviewer or spend ceiling. A denied command does not authorize `danger-full-access` or a bypass flag. See [approval controls](https://learn.chatgpt.com/docs/agent-approvals-security).

Codex discovers global and project `AGENTS.md`, overrides, and configured fallback filenames. `CLAUDE.md` is not a default discovery name, but may be configured or read explicitly. Copy relevant conventions into the ticket when they would otherwise be absent. See [instruction discovery](https://learn.chatgpt.com/docs/agent-configuration/agents-md).

## Recovery

- Missing CLI: report the failed version check and the needed installation. Use the environment's existing install method if installation is authorized.
- Authentication failure: the user can run `codex login`. `codex login status` checks login without exposing tokens. This machine reported ChatGPT authentication during this review.
- Unsupported flag or model: inspect the resolved executable's help. `codex update` is available in this installation. A listed model may still be unavailable to the account; substitute only an authorized model.
- Missing ticket, schema, or directory: fix the path before dispatch. A schema validation error is a failed report, not completed implementation.
- Denied write: compare the target with the ticket scope and configured roots. Correct an unintended working directory or report the access requirement; do not bypass the sandbox to complete the ticket.
- Failed install or service access: identify whether the cause is network policy, authentication, or the dependency itself. Enable access only within existing authorization, then resume with the original ticket context.
- Nonzero exit or interrupted run: retain the real process status and useful error text, inspect partial edits, and confirm the old process stopped before retrying.
- Report says files changed but the expected tree is unchanged: inspect `--cd` (`-Cd`) and compare staged, unstaged, untracked, and deleted files with the saved baseline. A clean plain `git diff` alone does not establish that nothing changed.
- MCP startup error: a required server can end the run; an optional server can fail while Codex continues. Stderr is printed on failure and suppressed on success by these wrappers.
- Encoding trouble: PowerShell explicitly uses UTF-8 for file reads and stdin. Keep tickets in files and inspect the captured error if text is damaged.

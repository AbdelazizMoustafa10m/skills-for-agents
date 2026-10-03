# Sol CLI reference

Checked on 2026-10-01 with codex-cli `0.159.3`, ChatGPT authentication, the refreshed local model catalog, and the official documentation below.

## Fast mode in headless runs

Use this configuration for `codex exec`:

```text
codex exec -m gpt-6.1-sol -c service_tier=fast --enable fast_mode -c model_reasoning_effort=medium -s read-only -c approval_policy=never --json --skip-git-repo-check -
```

Pipe the prompt through stdin. The wrapper also sets the working directory, captures the final answer, selects live or disabled native web search, and disables nested multi-agent delegation.

`/fast` is an interactive command. Headless runs use the same configuration through `-c service_tier=fast`; `--enable fast_mode` explicitly enables the feature. Codex maps `fast` to the request value `priority`. The installed catalog advertises `priority` under the name `Fast` for `gpt-6.1-sol`. See [Codex speed](https://learn.chatgpt.com/docs/agent-configuration/speed) and [service-tier configuration](https://learn.chatgpt.com/docs/config-file/config-reference).

These overrides apply only to the invocation and do not edit the user's config file. They are passed again on resume. Fast mode controls service tier; `model_reasoning_effort` independently controls reasoning effort. The helper chooses `medium` explicitly, avoiding inherited defaults.

The API guide accepts both `fast` and `priority`. API Fast mode can be downgraded by the service, and the API response identifies the tier actually used. The CLI's completion events inspected here did not expose a served tier, so the helper reports only `requested_service_tier`. A successful answer and short latency are not proof of the served tier. See [API Fast mode](https://developers.openai.com/api/docs/guides/fast-mode).

## Relevant CLI options

| Option | Use |
| --- | --- |
| `exec` | Run without the interactive TUI. |
| `-m gpt-6.1-sol` | Select the exact model. |
| `-c key=value` | Override config for this invocation. |
| `--enable fast_mode` | Enable the Fast-mode feature. |
| `-s read-only` | Restrict model-generated shell writes. |
| `-c approval_policy=never` | Return denied operations to the worker without waiting for user approval. |
| `-c web_search=live` | Enable current native web search. `disabled` turns that tool off. |
| `-C <dir>` | Set the working root. |
| `--json` | Emit JSONL events, including completion and usage. |
| `-o <file>` | Capture the final answer. |
| `--skip-git-repo-check` | Allow research directories outside Git. |
| `exec ... resume <id>` | Continue the same task. Put `-s` and `-C` before `resume`. |
| `--ephemeral` | Avoid persistent session rollout files; omitted by the helper to support resume. |
| `--output-schema <file>` | Request a JSON-schema-shaped answer when a workflow requires one. |

See [non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode) and [developer commands](https://learn.chatgpt.com/docs/developer-commands). For the installed binary, use `codex exec --help` and `codex exec resume --help` when flags differ from online documentation.

## Usage and availability

Codex Fast mode uses included subscription limits at 2.5 times the Standard rate. Purchased credits and Enterprise pay-as-you-go use twice the Standard rate. These are billing multipliers, not speed guarantees. Model access depends on the account and workspace. See [Codex speed and usage](https://learn.chatgpt.com/docs/agent-configuration/speed).

For API billing, GPT-6.1 Sol Fast mode costs twice its Standard token rates. API Fast mode is unavailable with EU data residency for this model. Do not apply API dollar prices to a ChatGPT subscription or infer data residency from the user's physical location. See the [GPT-6.1 Sol model page](https://developers.openai.com/api/docs/models/gpt-6.1-sol).

## Diagnose a failed run

Check `codex --version`, `codex login status`, and, if needed, `codex debug models`. The model catalog establishes advertised support; a live call establishes account access. Preserve the requested model and Fast setting when repairing a failed run.

The helper uses the CLI already on PATH and saved authentication. On Windows it runs the npm JavaScript launcher through Node, avoiding batch-shell argument reinterpretation; native executables work directly. It sends the prompt as UTF-8 stdin, keeping quotes and multiline text out of argv.

The process inherits Codex configuration and tool startup behavior. An optional MCP server may fail while the model still completes. A required dependency failure, missing final answer, incomplete turn, or mismatched resume ID prevents accepting the result. Keep relevant stderr, but redact credentials and signed URLs before sharing diagnostics.

The caller owns cancellation and timeouts. If a call is interrupted, check whether Codex is still running before starting another. No wrapper setting caps spending or proves all tools are read-only; use only capabilities permitted by the task.

## Verification performed

On 2026-10-01, the helper passed five offline tests covering new and resumed invocation settings, completion checks, failed turns, session mismatch, UTF-8 stdin, shell characters, and exit propagation. The Claude skill validator reported no errors or warnings.

A local HTTP test endpoint received `model: "gpt-6.1-sol"` and `service_tier: "priority"` from a real `codex exec` process configured with `service_tier=fast`. That verifies request serialization, not production service delivery.

A live ChatGPT-authenticated Sol run audited a candidate command using local CLI checks and current official web sources. A follow-up retained the same session ID and recalled its audit reference and finding. Both helper calls exited 0. The resumed `usage` values were cumulative for the session; do not treat them as that turn's incremental usage or a billing total. Automatic skill selection by Claude and execution on POSIX were not tested.

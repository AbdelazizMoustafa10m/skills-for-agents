---
name: orchestrate
description: Coordinate specialist workers and reviewers while the main session manages scope, handoffs, and acceptance. Use when orchestration is requested or coordinated delegation is appropriate under the host's delegation rules. The council skill owns a council of several models on one question.
---

# Orchestrate

You coordinate this task. Split the requested outcome into bounded pieces, hand the substantial ones to workers, and decide what to accept. Delegate work that can run in parallel, that needs a reviewer who has not seen your reasoning, or whose output is too noisy to keep in the main thread. Do small lookups and small fixes yourself.

## Delegation tool

Use the host's own delegation tool and follow its rules for briefs, background runs, cancellation, and worktrees. Those rules take precedence over this skill.

- In T3 Code, use `delegate_task` for another provider's model or a separate checkout, and the native Agent tool for Claude workers.
- In plain Claude Code, use the Agent tool for Claude workers. For another model family, use Herdr when `hc server status` succeeds: the Herdr section of [council](../council/SKILL.md) holds the launch command for each model and the rules verified on the user's machine. Those commands are read-only; for a worker that edits files, replace the read-only flags. An Antigravity worker creates files and runs commands without a prompt with `agy -p "<task>" --model <model> --dangerously-skip-permissions --sandbox`; with `--mode accept-edits` alone it stops at its first shell command. Without Herdr, tell the user that this host cannot reach another model family.

## Model preferences

Pick the newest version of each model that the host offers.

| Work | Model |
| --- | --- |
| Implementation, research, scouting, documentation, plans, visual artifacts | Claude Opus at xhigh effort, or Gemini Neon at xhigh effort through Antigravity |
| Review: code review, audits, second opinions on a design or a plan | GPT Astra or GPT Sol. They review only; do not give them implementation work. |
| Advice on a consequential unresolved decision | Claude Fable. It returns advice, not files. |
| A standalone visual-explainer page | The `explainer-author` agent, then the `explainer-reviewer` agent. The reviewer edits the page, so start it after the author finishes. |

These are preferences, not proof that a model is available. If the host cannot provide one, say so. Do not substitute another model without telling the user.

## Acceptance

Accept a worker's result only when its artifact exists, satisfies the brief, and its test or review evidence refers to the version delivered. A success label, a partial report, or an unanswered question is not completion.

- Send findings back to the worker that owns the work, and check the affected parts again after its edits.
- Reviews of separate branches do not verify the merged result. Check the combined result.
- When a worker fails or a dependency is unavailable, keep the actual error and any useful partial result. Block the tasks that depend on it and continue the independent ones.

Finish when the requested acceptance conditions are met, or report what remains blocked. List the artifacts, the validation evidence, and the open items.

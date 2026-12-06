# skills-for-agents

Agent skills I use with Claude Code and Codex CLI. Each folder under `skills/` is a self-contained [Agent Skill](https://agentskills.io/specification): a `SKILL.md` plus optional references and scripts.

| Skill | What it does |
|---|---|
| [`be-bold`](skills/be-bold/SKILL.md) | Pursue a result that sounds unreasonable by an approach normally ruled out as too much work, such as a full rewrite or replacing a core assumption. |
| [`codex-counsel`](skills/codex-counsel/SKILL.md) | Consult OpenAI's Codex CLI (a different model family; default model gpt-6-astra) for an independent, read-only second opinion. |
| [`codex-implementer`](skills/codex-implementer/SKILL.md) | Delegate hands-on implementation to OpenAI's Codex CLI (a GPT-family coding worker; default model gpt-6-astra) while Claude stays the manager: Claude writes a scoped ticket with checkable acceptance criteria, Codex edits files in a workspace-write sandbox, and Claude reviews the diff, runs the checks, and iterates until it lands. |
| [`codex-sol`](skills/codex-sol/SKILL.md) | Delegate bounded research, analysis, codebase scouting, or audits to GPT-6.1 Sol through Codex CLI in Fast mode. |
| [`commit-message`](skills/commit-message/SKILL.md) | Draft conventional commit messages from staged changes. |
| [`design-motion-principles`](skills/design-motion-principles/SKILL.md) | Implement or audit UI animation and motion, drawing on Emil Kowalski, Jakub Krehel, and Jhey Tompkins: transitions, animated hover states, micro-interactions, enter/exit animations, gestures, and reduced-motion fallbacks in React, Framer Motion, CSS, or HTML. |
| [`design-taste-frontend`](skills/design-taste-frontend/SKILL.md) | Anti-slop frontend skill for landing pages, portfolios, and redesigns. |
| [`emil-design-eng`](skills/emil-design-eng/SKILL.md) | Apply Emil Kowalski-inspired UI restraint and component polish when that style is requested, or consult a focused supporting recipe. |
| [`frontend-craft`](skills/frontend-craft/SKILL.md) | Build, refine, redesign, or audit web interfaces with WCAG 2.2 accessibility: components, pages, settings or onboarding screens, dashboards, data tables, design systems, responsive layouts, and data visualizations. |
| [`handoff`](skills/handoff/SKILL.md) | Compact the current conversation into a concise handoff for another agent. |
| [`orchestrate`](skills/orchestrate/SKILL.md) | Coordinate specialist workers and reviewers while the main session manages scope, handoffs, and acceptance. |
| [`teach`](skills/teach/SKILL.md) | Teach the user a new skill or concept, within this workspace. |
| [`tech-docs`](skills/tech-docs/SKILL.md) | Generate professional Architecture Documents, Software Design Documents (SDD/TDD), and Architecture Decision Records (ADRs) using SOTA templates based on C4+arc42, Google-style design docs, and Structured MADR formats. |
| [`unslop`](skills/unslop/SKILL.md) | Rewrite or review human-facing prose to remove generic AI mannerisms while preserving meaning, facts, uncertainty, citations, intended voice, and project conventions. |
| [`writing-for-agents`](skills/writing-for-agents/SKILL.md) | Write and revise documents that an agent reads as instructions, including skills, AGENTS.md, CLAUDE.md, system prompts, tool and MCP descriptions, subagent briefs, and one-off work prompts. |

## Install

Copy or symlink a skill folder into your agent's skills directory:

```bash
ln -s "$PWD/skills/unslop" ~/.claude/skills/unslop   # Claude Code
ln -s "$PWD/skills/unslop" ~/.codex/skills/unslop    # Codex CLI
```

`codex-counsel`, `codex-implementer`, and `codex-sol` call the Codex CLI from another agent, so install them in Claude Code, not in Codex.

## Licenses

MIT, see [LICENSE](LICENSE). Several skills adapt upstream work and also carry that project's license or notice in their folder: `design-motion-principles`, `design-taste-frontend`, `emil-design-eng`, `frontend-craft`, `teach`, `unslop`, and `writing-for-agents`.

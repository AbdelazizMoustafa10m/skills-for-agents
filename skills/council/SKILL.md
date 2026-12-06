---
name: council
description: Convene the user's council, five frontier models on three harnesses, for independent answers to one hard question, then weigh the answers into a decision. Covers an architecture decision, a critical bug analysis, a review of a critical change, a novel solution to a difficult problem, and an idea that is not yet well defined. Use only when the user asks for the council. A routine review or a single second opinion does not need it.
---

# Council

The council gives you several independent answers to one hard question. The members supply analysis and ideas. You verify them, weigh them, and decide.

## Members

| Member | Harness | Model | Effort |
| --- | --- | --- | --- |
| Claude Opus 5.5 | Claude Code | `claude-opus-5-5` | xhigh |
| Claude Fable 5.2 | Claude Code | `claude-fable-5-2` | xhigh |
| GPT Astra 6.2 | Codex | `gpt-6.2-astra` | xhigh |
| GPT Sol 6.2 | Codex | `gpt-6.2-sol` | xhigh |
| Gemini 4 Neon | Antigravity | `gemini-4-neon-xhigh` | xhigh |

Antigravity names each effort level as its own model, so the model name of the Gemini member already contains the effort. `agy models` lists the names.

You, the main agent, are not a member. Start all five, also a member that runs your own model: it answers without your conversation history.

If the user names other members for this request, use those. If a member cannot be reached, continue with the others and tell the user which member is missing and why. Do not substitute another model.

## Before you convene

Before a review of an implementation, address outstanding review comments, fix the issues you already know, and run the relevant checks. Give the council the updated work. Skip this when the user wants to discard the implementation and explore new ideas.

## Write the brief

Write one brief and give every member the same text. A member has none of your conversation, so the brief must stand alone.

- State the user's request as the user gave it. Include a lead or preference the user stated, and mark it as the user's.
- Add the context a member needs: the files or the diff, the intent, the scope, the constraints, the evidence, the check results, and what was tried and failed.
- Leave out your own hypothesis and your preferred answer. A member that receives your conclusion tends to confirm it.
- Tell the member to work read-only and not to start subagents, delegates, or a council of its own.
- Tell the member that nobody can answer questions during the run, so it must state its assumptions and name the facts it could not check.
- Ask for the result that fits the request:

| Request | Ask each member for |
| --- | --- |
| Review of a change | Consequential defects with file, line, and effect, then a score out of 10 |
| Decision or architecture | A recommendation, its reasons, the main risks, and the evidence that would change its mind |
| Hard problem or bug analysis | Its own analysis of the cause, the solution it would choose, and the alternatives it rejected with reasons |
| Idea that is not well defined | Its own statement of the problem, the direction it would take, and the open questions that matter most |

## Start the members

Start all members in parallel, each in a new session.

### In T3 Code

Call `orchestrator_capabilities` to resolve the five models. Then start one `delegate_task` per member with that model's effort option set to `xhigh`. The Gemini member runs on the Antigravity provider, which lists it as `gemini-4-neon` and takes the effort in its `thought_level` option. T3 Code's own delegation rules take precedence over this skill.

### In Herdr

Use this path when `delegate_task` is not available and `hc server status` succeeds. The steps below are enough for a normal run. They were verified on this Mac on 2026-11-23 with `hc` 0.1.21: a plain Claude Code session started the five members, collected five answers, and removed its terminals and `.council`. The Antigravity member's permissions were widened on 2026-11-25 and checked alone: it searched with Exa, `parallel-cli`, and `firecrawl`, read shared memory, and was refused a file write. The note on Codex as the main agent comes from the user's Windows machine and was not checked here. For anything they do not cover, `hc --skill` prints the full manual; where it differs from these steps, follow the steps.

1. Write the brief to `.council/brief.md` inside the project folder. A Claude member cannot read a file outside its folder without a permission prompt. Beside it, write `.council/agy-member.json` with this one line. It lets the Antigravity member read every file, run shell commands, and call every MCP tool, so it can search the web and read shared memory as the other members do. It blocks only the file-writing tool:

   ```json
   {"permissions":{"deny":["write_file(*)"],"allow":["read_file(*)","mcp(*)","command(*)"]}}
   ```

   Keep the deny rule. Without it, the first attempt to write a file ends the member's run without an answer; with it, the member gets a refusal and continues. A shell command can still write a file, so the brief's instruction to work read-only is what keeps this member from changing the project.

2. Start each member with `hc run --bg --name <name> --cwd <project folder> <command>`. The task is this one line: `Read .council/brief.md and follow it.` A one-line task works on every machine. On Windows, Codex rejects a launch argument with a line break and does not submit a long message pasted with `hc send`; on macOS it accepts both.

| Name | Command |
| --- | --- |
| `council-opus` | `claude "<task>" --model claude-opus-5-5 --effort xhigh --disallowedTools "Edit,Write,NotebookEdit"` |
| `council-fable` | `claude "<task>" --model claude-fable-5-2 --effort xhigh --disallowedTools "Edit,Write,NotebookEdit"` |
| `council-astra` | `codex --no-daemon -m gpt-6.2-astra -c model_reasoning_effort=xhigh -s read-only "<task>"` |
| `council-sol` | `codex --no-daemon -m gpt-6.2-sol -c model_reasoning_effort=xhigh -s read-only "<task>"` |
| `council-neon` | `agy -p "<task>" --model gemini-4-neon-xhigh --mode plan --settings .council/agy-member.json` |

3. Wait with `hc wait <name>`. A Codex member that reports `idle` at turn 0 has not started its turn, so wait again until it reports `done`. The Antigravity member is finished when it exits. If it prints `no output produced`, it called a tool that needs a permission; the message names the permission, and the member has no answer.
4. If a member reports `blocked`, read its screen. It shows a permission prompt, usually "trust this folder" for a Claude member in a folder the user has not opened with the Claude Code CLI. Ask the user. Do not answer the prompt yourself.
5. Read each answer with `hc read --lines 400 <name>`. Raise the line count if the answer is cut off.
6. When you have the answers, end the members you started with `hc kill <name>` and `hc rm <name>`, and delete `.council`.

If you run in Codex, `hc` cannot reach Herdr from inside the Codex sandbox, so each `hc` command needs the user's approval.

### Anywhere else

Tell the user that this host cannot reach the council. Do not replace the council with subagents of one model family.

## While the members work

Do not wait idle. When an answer arrives, check its claims against the code or the evidence at once, and decide what you accept while the other members run. Do not edit files while a member still reads the same checkout.

## Decide

1. Verify. Check each consequential claim against the code, the logs, or the sources before you rely on it. A claim that several members share still needs this check.
2. Compare. Find where the members agree, where they disagree, and what only one member raised. Keep an idea from a single member in view: on a hard problem the best answer can come from one member.
3. Conclude. State your decision or your recommended solution, and give the reasons. You may combine parts of several answers, or reject all of them, when the evidence supports that.

Report to the user:

- Your conclusion and the reasons.
- Where the members agreed, and where they disagreed, with who held which position.
- Serious candidates that you rejected, and why.
- What remains open, and any member that failed or was unavailable.

For a review, add the scores to the report:

```markdown
## Council review

Rounds: 2

| Member | Round 1 | Round 2 |
| --- | --- | --- |
| Claude Opus 5.5 | 7/10 | 9/10 |
| Claude Fable 5.2 | 6/10 | 9/10 |
| GPT Astra 6.2 | 8/10 | 10/10 |
| GPT Sol 6.2 | 7/10 | 9/10 |
| Gemini 4 Neon | 7/10 | 9/10 |
```

If a member gives no score, write `no score`. Do not invent one.

## Further rounds

One round is the default. Run another round when you changed the work after a review and it needs a new check, or when the user asks.

- Start every round with a new session per member. Brief it as in round 1, with the current state of the work.
- Do not send earlier answers or your replies to them. A reviewer that receives a recap scores the same change higher. Check the earlier findings against the code yourself.
- Stop when no member reports a consequential defect. After three rounds, ask the user before you start another.
- Keep the scope of the original request. A later round is not a reason to add work.

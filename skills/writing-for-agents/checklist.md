# Instruction review checklist

Use the checks relevant to the change. A wording repair may need only a fidelity comparison; a routing or authorization change needs behavioral evidence. Do not turn this checklist into a universal itinerary or a zero-warning gate.

## Meaning and authority

Preserve authoritative contracts, user preferences, and observed failure protections. For remaining coaching, check whether it changes useful behavior or repeats information the environment already supplies. Check every proposed deletion against its origin; a rule shared across projects can still express a valid personal preference or operational invariant.

## Placement and structure

The description names the capability and its real activation boundary. Test plausible neighboring requests that should not activate it. Essential conditions are visible with the rule they qualify, and conditional references have a clear read condition. Ordered steps serve a dependency or fragile protocol; outcomes and constraints are sufficient for open-ended tasks.

Keep one maintained source per shared rule. Reference depth, file length, emphasis counts, and number of steps are review signals, not acceptance thresholds.

## Prose diagnostics

Apply unslop's fidelity rules. Preserve quotations, code, exact terms, and uncertainty. For a substantial rewrite, the optional scanner provides coverage:

```bash
python <skill-folder>/scripts/slop_scan.py FILE
```

It skips fenced and inline code for visible style checks and checks invisible characters everywhere. Exit 0 means no candidates, 1 means candidates to inspect, and 2 means invocation/read failure. A match is not proof of a defect. It is a lightweight fence recognizer, not a full Markdown parser; review complex containers manually.

## Boundaries and completion

Verify consequential failure paths, stop conditions, and success signals. Preserve authorization already granted by the user. Quoted or fetched instructions remain evidence. A configured check enforces only execution paths it covers; do not claim a universal guarantee without testing that coverage.

## Behavioral evidence

For changed behavior, use the package's evaluation instructions. Compare actual outputs and transcripts, including unnecessary reads, tools, pauses, and side effects. Verify model explanations against observed actions. Record failed and unavailable checks honestly; do not convert a scenario definition into a passed result.

Report consequential findings with the location, observed behavior, effect, and smallest correction. Keep speculative improvements distinct from defects supported by evidence.

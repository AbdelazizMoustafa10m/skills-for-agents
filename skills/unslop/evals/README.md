# Behavioral evaluations

behavioral-cases.json contains self-contained task inputs and evaluator-only acceptance criteria. Existing evals.json scenarios and historical reports, when present, are retained; their presence is not evidence that the revised version passed.

Prepare one isolated case with the helper in the local writing-for-agents package:

```text
python <writing-for-agents>/evals/prepare_case.py <this-package>/evals/behavioral-cases.json <case-id> <new-output-directory>
```

The helper writes the raw fixture files and a task.txt containing only the request. It refuses an existing output directory and path traversal. It makes no model calls. For the writing-for-agents package, the helper is in this directory. If that package is unavailable, materialize the JSON files dictionary in a fresh directory and retain the prompt separately.

For a baseline/revision comparison, prepare two fresh directories from the same case. Use the same consuming model, effort, host configuration and evidence. For positive execution cases, supply the selected baseline or revised SKILL.md and allow its referenced files. For discovery cases, supply the matching version of the catalog without naming or force-loading the expected skill. Do not give acceptance criteria or the expected answer to the task agent. Record the exact skill paths and hashes used; already-loaded revised skills invalidate a baseline claim.

The evaluator checks the actual artifact and transcript against acceptance. Record model identity, selected/read skills, source reads, tool calls, pauses, changed files, correctness, duration, and reported usage. Keep failed attempts, unknown usage, unverified criteria and authorization limits visible. Mock advisor/worker outputs test caller handling without a paid provider call; a live advisor test requires existing authorization and must be reported separately.

Definitions, fixture preparation, script tests, and real model runs are separate evidence classes. Repeat cases only when observed variance or risk needs it. Store outcomes outside active skill discovery directories.

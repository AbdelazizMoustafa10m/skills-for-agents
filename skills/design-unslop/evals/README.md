# Behavioral evaluations

`behavioral-cases.json` contains self-contained task inputs and evaluator-only acceptance criteria. These are evaluation definitions; their presence is not evidence of passed model runs.

Prepare one isolated case with the helper in `writing-for-agents`:

```sh
python3 global/skills/writing-for-agents/evals/prepare_case.py global/skills/design-unslop/evals/behavioral-cases.json <case-id> <new-output-directory>
```

For baseline vs revision comparisons, prepare two fresh directories from the same case and run the same consuming model and host setup. For discovery cases, provide the skill catalog without naming or forcing `design-unslop`. Do not pass `acceptance` criteria to the task agent.

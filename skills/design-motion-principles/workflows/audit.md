# Audit motion

Review the named surface without editing it unless fixes are requested. Inspect project context, relevant source, actual animations, and available rendered behavior. Choose the useful designer perspective from the brief; no routine weighting confirmation is required.

Use [the audit checklist](../references/audit-checklist.md), [accessibility](../references/accessibility.md), and [anti-checklist](../references/anti-checklist.md) as diagnostic references. Load only relevant designer sections. A conditional render without AnimatePresence is not inherently defective. Recommend motion only when evidence shows that it would clarify state, continuity, or feedback in this context.

Rank findings by user impact and evidence. Record the file/line or rendered observation, consequence, and scoped recommendation. Distinguish defects from optional aesthetic alternatives and unverified hypotheses. Do not fabricate findings to fill a lens or report section.

For a substantive audit, retain the chosen HTML report capability: read [output format](../references/output-format.md) and its templates. Honor requested inline output, including `--terminal`, `--inline`, and `--no-html`; a small focused review can stay inline without a flag. The report template is an output design, not a requirement to manufacture three perspectives or demonstrations of problems that were not observed.

For HTML output, write under the audited project’s `motion-audits/` directory unless the user chose a destination. Label simplified demos as illustrative; keep them controllable and reduced-motion-aware. Inspect the report in a browser when available. If opening fails, report the path and exact failure without claiming visual verification. Do not modify `.gitignore` or publish the artifact as part of a local audit.

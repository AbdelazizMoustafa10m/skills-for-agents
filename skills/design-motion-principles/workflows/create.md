# Create or fix motion

Inspect the requested component, project conventions, installed libraries, and acceptance checks. Infer the user's goal and relevant perspective from the request. Clarify only consequential unresolved intent; do not stop for routine weighting approval.

Read the relevant recipe in [the cookbook](../references/motion-cookbook.md), [accessibility](../references/accessibility.md), and any applicable [gotchas](../references/creation-gotchas.md). Load a designer reference only when that perspective changes the decision; a small press-state fix needs no reading bundle.

Choose whether motion helps this state change. Keep frequent operations responsive. Entry does not always need blur, translation, or a spring. Use the existing easing when suitable. Prefer transform/opacity for inexpensive animation; use other properties when the effect needs them and verify performance rather than applying a blanket ban.

Implement the authorized behavior with cleanup and reduced-motion access in the same change. Do not hide content pending an animation that might not run. Preserve native semantics, focus, keyboard alternatives, and touch operation.

Run focused checks and, when available, inspect the interaction in a browser at relevant widths with motion enabled and reduced. Include interruption and content growth where applicable. Report what changed, why, and the checks actually performed.

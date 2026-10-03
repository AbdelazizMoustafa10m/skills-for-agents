# Motion audit checklist

Use relevant checks to investigate the requested surface. Evidence and user impact determine findings and severity; a recipe mismatch is not automatically a defect.

## Behavior and access

- Is the state understandable before animation starts, after it ends, and if it never runs?
- Does reduced motion preserve complete content, controls, and focus access, including a runtime preference change?
- Does keyboard operation remain immediate and free of traps or offscreen focused controls?
- Can repeated pointer input interrupt or retarget motion without queued work or jumps?
- Are drag alternatives available and hover effects appropriate for touch?
- Can users pause applicable looping content, and is semantic state conveyed without motion or color alone?

## Motion purpose

Inspect transitions relevant to the task: popovers, panels, tabs, expandable content, loading, and feedback. A missing transition, AnimatePresence wrapper, blur, spring, or exit effect is not inherently a problem. Recommend an animation only when it improves this user's understanding or feedback; keep static behavior when it works.

Assess frequency, timing, easing, scale, transform origin, and enter/exit balance against project conventions. High-frequency interactions often benefit from less movement. Longer expressive animation can fit a low-frequency story. Optical alignment and press feedback are useful polish opportunities when the surface needs them.

## Rendering and verification

Check flashes during delayed entry, stale transforms, cleanup, layout shifts, content growth, and resize. Profile suspected expensive layout, clipping, filters, or many simultaneous elements. Compositor behavior depends on the actual browser and implementation. Prefer targeted `will-change` over a global hint.

Record which keyboard paths, widths, preferences, browsers, or devices were tested. Source inspection does not prove rendered behavior. Classify a blocked task, inaccessible content, or unusable focus by its concrete impact; classify optional timing/style changes as opportunities. Do not assign a universal severity based on a property name or duration threshold.

# Motion accessibility

Reduced motion must preserve complete content and function. A global near-zero duration rule does not guarantee final state, reveal clipped content, or stop JavaScript-driven movement.

Build the working non-animated layout first. Gate decorative movement behind `prefers-reduced-motion: no-preference`; for JavaScript effects, react to preference changes and clean up transforms, pinning, timers, and listeners. When motion is reduced, expose all panels through normal flow or an accessible user-controlled scroll region. Do not leave a horizontal track clipped after disabling its animation.

```css
.reveal { opacity: 1; transform: none; }
@media (prefers-reduced-motion: no-preference) {
  .reveal { animation: reveal-entry 200ms ease-out; }
}
@keyframes reveal-entry {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: none; }
}
```

Replace functional movement with an immediate state change, text/status feedback, or a restrained transition where useful. Remove decorative zoom, spin, parallax, and unnecessary loops. Provide controls to pause applicable moving content. Preserve a non-motion indication of status; do not rely only on color.

Verify complete keyboard navigation, focus visibility, pointer/touch alternatives, and resize/content growth with motion enabled and reduced. Check both initial reduced motion and a runtime preference change. Record actual browser evidence separately from code inspection.

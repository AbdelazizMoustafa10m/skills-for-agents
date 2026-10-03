# Motion creation checks

Inspect the checks relevant to the changed interaction. These are diagnostic questions, not a requirement to apply every effect or replace established values.

- Does motion explain state, orientation, continuity, or feedback? Keep frequent operations responsive; keyboard input must not wait for animation.
- Do the entry, exit, scale, and easing fit this component? Custom curves, springs, blur, and press scale are optional tools. An existing CSS easing can be appropriate.
- Does the transform origin match the anchor? Popovers often relate to their trigger; centered modals may remain centered.
- Can rapid input interrupt or retarget the animation without queuing or jumping? Test the mechanism actually used rather than assuming all keyframes or transitions behave identically.
- Does the cost fit the target device? Prefer transform/opacity where suitable, use `will-change` narrowly, and profile needed layout or filter effects.
- Does reduced motion preserve all content and function? Provide a working baseline instead of only shortening animation duration. Remove or simplify large zoom, spin, parallax, and unneeded loops.
- Can users pause relevant ambient animation? Keep semantic state visible without movement.
- Does the result fit the brief and existing code? Infer the useful designer perspective; ask only about consequential unresolved intent.

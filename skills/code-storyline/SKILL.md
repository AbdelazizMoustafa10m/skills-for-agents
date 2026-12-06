---
name: code-storyline
description: Explain how code works as a code storyline, which splits the actual source into readable code blocks, arranges them left to right from an entry point (entry, called helpers, class methods, data types), connects them with labeled call, data-access, and type arrows, and walks through one relationship at a time, usually as a navigable HTML canvas. Use when the user wants to understand how a function, class, feature, file, or request path works across several blocks, for example "explain how this works", "walk me through this flow", "trace what happens when X is called", "visualize this code", or asks for a code storyline or code map. Not for code review, refactoring, architecture decisions, or diagrams that do not need source code in them.
---

# Code storyline

Explain code the way the graphicule.dev reel "Code is too hard to read" does: cut the real source into blocks, lay the blocks out by how they relate, and guide the reader through the map from an entry point. The reader should finish able to find the entry point, follow each arrow to the code that creates it, say what changes on success, and name the errors that stop it.

The code is the authority. Narration, naming, and layout can suggest a relationship that the code does not contain. Draw only what the code shows, and label anything inferred.

## Boundaries

- Read the code; do not edit, format, or refactor it. Write the spec and the HTML outside the explained repository (a scratch or temp directory) unless the user names a location.
- Do not invent behavior. When a callee is outside the code you can read (a library, an injected dependency, a dynamic dispatch target), say so instead of describing what it probably does.

## 1. Fix the question and the entry point

State the behavior as one question, for example "What does `processOrder` change when it succeeds, and where can it fail?" Choose the entry point from the code: the public function, handler, command, or method that starts the behavior. When several are plausible (a route handler and the service it calls, or two public methods), pick one and say which and why in the overview.

For a large codebase, explain a slice: the blocks on this behavior's path, not every file it touches.

## 2. Cut the source into blocks

Make one block per function, method, constructor, interface, type, or other definition the story needs. A block shows the real source with exact identifiers, the file path, and line numbers.

- Keep a class's methods inside a visible class boundary that shows the class's opening and closing lines. Each member stays its own block, so the layout can order members by the story.
- For a long block, show the lines that matter and mark the rest as omitted. Never paraphrase code inside a block; the location points to the full source.
- Leave out definitions the question does not need. If a reader might look for one, say it was left out.

## 3. Map the relationships

Every arrow carries one relationship and cites the code that creates it.

| Kind | Draw it when the source block... | Evidence |
|---|---|---|
| `call` | runs the target, directly or through an instance or `this` | the call expression |
| `data` | reads or writes state that the target defines: a field, map, constant, or global | the access expression |
| `type` | names the target as a type: parameter, return, field, generic, `extends`, `implements` | the type annotation |

Containment is not an arrow. Show it with the class boundary. Draw one `data` edge per pair of blocks and name the fields in its label; highlight the other access lines in the step instead of adding parallel edges.

Keep these meanings apart:

- Number calls in evaluation order, not text order: in `outer(inner())`, `inner` runs first. Stacking blocks in one column implies neither sequence nor concurrency, so say in the label or a note when a call is conditional, runs once per loop iteration, or starts asynchronous work that can overlap (`Promise.all([a(), b()])` starts `a`, then `b`, and their work can overlap).
- A constructor runs when the object is created, not each time a method runs. The expression that creates the object (`new Box()`, `Box()`) gets a `call` edge to the constructor block; later method calls are separate edges. A method that uses a field the constructor stored gets a `data` edge to the constructor, not a call.
- Type and data arrows are not execution steps. Only `call` arrows describe what runs, and the walkthrough states their order.
- Draw a type or data edge only where the code names the target. In the reel, the narration says the `Inventory` class uses `Product` and `Order`, but the `Inventory` code names only `Product`; `processOrder` and `reserveOrderStock` are the blocks that take an `Order`.
- Label an edge as inferred when the code does not prove it (dynamic dispatch, callbacks, events, reflection, configuration), and say what the inference rests on.

## 4. Arrange the map

Lay the blocks out mainly left to right in the order a reader needs them: the entry point, the helpers it calls, the class methods they reach, then the data definitions. Put sibling helpers in one column in call order. Inside a class boundary, order members by the story (caller before callee), not by file order. When a cycle or a shared dependency prevents a strict left-to-right order, keep the real edges and let them loop. Do not drop an edge to make the picture tidier.

## 5. Write the walkthrough

Make one step per relationship, in the order a reader follows it: start at the entry point, follow one call, inspect the called block, then the data it uses. The layout stays fixed; each step changes only what is lit and highlighted.

- Put each explanation beside the line it explains, as a short note: a condition, a return value, a state change, or an error that changes the outcome. Use one or two sentences and exact identifiers in backticks.
- Keep the step text to the relationship being followed. Detail belongs in the notes beside the code, not in a paragraph under the map.
- Cover the success path end to end, and every error path that changes what the caller sees or what state remains. When an error can stop the flow midway, say what has already changed.
- Finish with a step that lists what changed on success.

## 6. Choose the output

Build the HTML canvas when the story has three or more blocks or the user wants a visual. Use the compact Markdown form when the story has one or two blocks, the user wants a quick answer in the terminal, or no file output is wanted. A particular renderer is never required to explain code; the Markdown form keeps the same order, code, and notes.

### HTML canvas

Read [the spec format](references/spec-format.md), write the spec JSON, then build and check it:

```bash
python3 <skill-dir>/scripts/build_storyline.py storyline.json -o storyline.html --render-check
```

The builder copies code from the files by line range, character for character, so the page shows the real text; do not paste code into the spec when the file exists. It rejects an edge unless its `evidence` is on exactly one shown line of the source block and its `symbol` links that evidence to the target. When the same call appears twice, choose the occurrence with `from_line`. When the call site and the definition use different names (an import alias, a constructor), give `target_symbol`, plus binding evidence unless the reference's constructor rule covers the call. Fix the spec instead of loosening an edge.

The render check opens every step in headless Chrome at 1440×900, 669×900, and 390×844. It reports code drawn smaller than 10 px, highlighted lines that are clipped or outside the view, and notes that cover focused code. A step that cannot fit on the map at a readable size is shown as a list of its blocks in reading order instead of being clipped; on a desktop window, prefer steps that fit, by focusing fewer or closer blocks. Exit code 3 means the check did not run (no Chrome or Chromium); report that the visual check was not done.

### Compact Markdown

````markdown
**Question:** What does `apply_discount` return for an expired code?
**Map:** `apply_discount` (entry) → `Coupon.is_valid` → `Coupon.expires_at` (data)

**1. `apply_discount`** · entry · `billing/discounts.py:40-52`
```py
<the real source lines>
```
- L43 → call 1 `coupon.is_valid(now)`. An invalid coupon returns the original `total`.

**2. `Coupon.is_valid`** · method of `Coupon` · `billing/coupon.py:18-21`
...
````

Keep each note directly under the block it explains, name the class a method belongs to, and give file and line references.

## 7. Check before presenting

The builder and render checks are structural. Also confirm that:

- the overview names the entry point and why it was chosen;
- following the steps in order traces the success path, and each consequential error appears at the line that throws or returns it;
- no arrow claims more than its evidence line shows;
- when screenshots are possible (for example `chrome-headless-shell --screenshot=step.png --window-size=1440,900 "file:///.../storyline.html#step=3"`), the overview and a few steps look right: code readable, class boundary visible, notes beside the right lines.

## 8. Present

Lead with the short answer to the question. Then give the page path and how to move through it (Next and Back, arrow keys, the Relationships list). Name anything inferred, omitted, or not verified.

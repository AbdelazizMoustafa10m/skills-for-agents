# Storyline spec format

`scripts/build_storyline.py` turns a JSON spec into one self-contained HTML page. The spec says which source lines become blocks, how the blocks are arranged, which relationships connect them, and what each walkthrough step shows. The builder copies code from the files, so the page always shows the real text.

## Minimal example

A hypothetical Python service; the line numbers refer to its files.

```json
{
  "title": "How checkout prices a cart",
  "question": "What does `checkout` compute before it charges the card?",
  "answer": "Overview text: the short answer, the entry point, and why it was chosen.",
  "source_note": "Optional caveat about the source, shown under the question.",
  "root": "../shop",
  "lang": "py",
  "nodes": [
    {"id": "checkout", "kind": "function", "role": "entry point", "file": "shop/checkout.py",
     "lines": [12, 30], "omit": [[18, 24]]},
    {"id": "Cart.total", "name": "total", "kind": "method", "file": "shop/cart.py", "lines": [20, 22]},
    {"id": "LineItem", "kind": "dataclass", "file": "shop/cart.py", "lines": [5, 9]}
  ],
  "groups": [
    {"id": "Cart", "kind": "class", "file": "shop/cart.py", "header_line": 12, "layout": [["Cart.total"]]}
  ],
  "layout": [["checkout"], ["Cart"], ["LineItem"]],
  "edges": [
    {"id": "e1", "from": "checkout", "to": "Cart.total", "kind": "call", "evidence": "cart.total()", "label": "call 1"},
    {"id": "e2", "from": "Cart.total", "to": "LineItem", "kind": "data", "evidence": "item.price * item.qty",
     "symbol": "price", "label": "reads price"}
  ],
  "steps": [
    {"title": "Start at `checkout`", "text": "The entry point: the route handler calls it, and it calls everything else here.",
     "focus": ["checkout"],
     "notes": [{"node": "checkout", "line": 13, "text": "Raises `EmptyCart` before any charge when the cart has no items."}]},
    {"title": "Call 1: `Cart.total`", "text": "The amount to charge comes from the cart.", "edges": ["e1"]},
    {"title": "Each line item's price", "text": "`total` multiplies price by quantity.", "edges": ["e2"]}
  ]
}
```

## Top-level fields

| Field | Required | Meaning |
|---|---|---|
| `title` | yes | Page title. Name the behavior, not the file. |
| `question` | yes | The behavior being explained, as one question. |
| `answer` | no | Overview text: the short answer and the chosen entry point. |
| `source_note` | no | Caveat about the source, such as "transcribed, not original". |
| `root` | no | Directory that node `file` paths are relative to. Relative to the spec file; default is the spec's directory. |
| `lang` | no | Default language for highlighting (`ts`, `py`, `go`, ...). Only `#` versus `//` comments depend on it. |
| `link` | no | Template that turns each block's location into a link. Placeholders: `{path}`, `{abs_path}`, `{line}`. For example `vscode://file/{abs_path}:{line}` or `https://github.com/org/repo/blob/<sha>/{path}#L{line}`. |
| `nodes`, `groups`, `layout`, `edges`, `steps` | | Described below. |

Prose fields (`answer`, `question`, `source_note`, step `title` and `text`, note `text`) render backticks as code. Everything else is plain text.

## Nodes: one code block each

| Field | Meaning |
|---|---|
| `id` | Unique among nodes and groups. Used in layout, edges, and steps. |
| `name` | Identifier the block defines; defaults to `id`. An edge's default `symbol` is the target's `name`, so set `name` when the id differs from the identifier (for example `"id": "Cart.add", "name": "add"`). |
| `kind` | Short badge: `function`, `method`, `constructor`, `interface`, `type`, `struct`, `module`, ... |
| `role` | Optional purpose label, at most a few words: `entry point`, `validation`, `writes stock`. |
| `file` + `lines` | Source file (relative to `root`) and `[first, last]` line range, inclusive. Preferred. |
| `code` + `start_line` | Inline source when no file exists, such as a snippet pasted into chat. Save it to a file first when possible. |
| `omit` | `[[first, last], ...]` ranges inside the block to replace with an "omitted" marker. Use it to shorten long blocks; never paraphrase code instead. |
| `lang` | Overrides the top-level `lang`. |

Lines are copied character for character, including tabs and trailing spaces inside strings. Only the display hides the indentation that every line of the block shares, so methods inside a class do not start halfway across the block; edge evidence is matched against the exact text.

## Groups: visible containment

A group draws a boundary around its member blocks and shows the container's opening and closing lines, for example `class Inventory {` and `}`. Use one for a class, struct with methods, module, or namespace whose members you split into separate blocks.

| Field | Meaning |
|---|---|
| `id`, `name`, `kind` | As for nodes. `kind` defaults to `class`. |
| `file` + `header_line` (+ `footer_line`) | Lines to show as the boundary's first and last code line. |
| `header` / `footer` | Literal text instead, when there is no file. |
| `layout` | The members' own columns, same shape as the top-level `layout`. Groups may nest. |

## Layout

`layout` is a list of columns from left to right; each column lists ids from top to bottom. Every node and group must appear exactly once, either at the top level or inside one group's `layout`. Columns are centred vertically.

Typical order: `[[entry], [helpers in call order], [class group], [data types], [types those types use]]`.

## Edges: relationships with evidence

| Field | Meaning |
|---|---|
| `id` | Unique; referenced by steps. Defaults to `e1`, `e2`, ... |
| `from`, `to` | Node or group ids. |
| `kind` | `call`, `data`, or `type`. See the table in SKILL.md. |
| `evidence` | Exact text from the `from` block: the call, access, or annotation that creates the edge. The arrow leaves from that line. It must match exactly one shown line, unless `from_line` picks one. |
| `from_line` | Source line number of the occurrence to use when the evidence appears more than once, such as the same `check()` before and after a mutation. |
| `symbol` | The identifier used at the call site. Must appear as a whole word in `evidence`. Defaults to the target's `name`. |
| `target_symbol` | The identifier on the target's side, when it differs from `symbol`. Must be on a shown line of the `to` block; the arrow arrives at the first such line, or at `to_line`. Defaults to `symbol`. |
| `to_line` | Target line number to arrive at, when the first match is not the right one. |
| `binding` | Required when `target_symbol` differs from `symbol`: `{"file", "line", "text"}`, where `text` is on that source line and names both, such as `import { compute as calc } from "./math"`. Not needed when the evidence constructs the class that the target's group header declares, and the target is that language's constructor: `new Box` to `constructor` (JavaScript, TypeScript), `Box(` to `__init__` or `__new__` (Python), `new Box` to `__construct` (PHP), `Box.new` to `initialize` (Ruby), `Box(` to `init` (Swift). The target node's `lang` selects the language. Everything else needs `binding`, including `super(...)`, a base-class name used under `class Child extends Base`, and languages not listed here. |
| `label` | Short text shown while the edge is active: `call 1`, `per item`, `reads products`. |
| `inferred` | `true` when the code does not prove the edge (dynamic dispatch, events, configuration). The label then starts with "inferred". Say in a note what the inference rests on. |

The builder rejects an edge when the evidence is not on a shown line of `from` (or matches several lines without `from_line`), when `symbol` is not in the evidence, when `target_symbol` is not in `to`, or when the two names differ without a binding. These checks catch invented, misattributed, and ambiguous edges. They cannot prove that the edge is the right one, so still read the code.

## Steps: the walkthrough

| Field | Meaning |
|---|---|
| `title` | One relationship or one block, for example "Call 2: `reserveOrderStock`". |
| `text` | One or two sentences under the title. Put detail in notes. |
| `edges` | Edge ids to activate. Their endpoints are focused and the evidence lines are highlighted automatically. |
| `notes` | `[{"node", "line", "text", "side"?}]`. Each note is placed beside its line, with a connector to it. `side` (`right`, `left`, `below`, `above`) is a preference; the renderer moves a note off focused code. |
| `lines` | `{"id": [n, ...]}`: extra lines to highlight. |
| `focus` | Extra ids to keep lit without an edge or note. |

Unfocused blocks and inactive edges are dimmed; the layout never moves. The camera frames all focused blocks and notes. When they are too far apart to read together, it frames the blocks that carry the step's notes, so put notes on the block the reader should look at. When even those do not fit at a readable size (usually a narrow window), the step is shown as a list instead: each focused block in order, its notes under it with line numbers, and each relationship as a row with its evidence. A "Show on map" button returns to the map.

## Commands and exit codes

```bash
python3 scripts/build_storyline.py SPEC.json --check                     # validate only
python3 scripts/build_storyline.py SPEC.json -o OUT.html                 # build
python3 scripts/build_storyline.py SPEC.json -o OUT.html --render-check  # build, then check in headless Chrome
```

| Exit | Meaning |
|---|---|
| 0 | Valid, built, and (with `--render-check`) no render issues. |
| 1 | Spec errors, or render issues. Each is printed on its own line. |
| 2 | The spec or the output could not be read or written. |
| 3 | The render check did not run: no Chrome or Chromium was found (set `CHROME=/path/to/browser`) or the page did not report a result. |

Warnings (a block that no step focuses, an edge no step walks, a long note) do not fail the build; resolve them unless they are deliberate.

The render check opens `OUT.html?check` at 1440×900, 669×900, and 390×844. For the overview and every step, it reports whether the step is on the map or listed, code rendered smaller than 10 px, highlighted lines on framed blocks whose full text is clipped or outside the view, notes that cover focused code or leave the view, and a listed step that scrolls sideways. It also notes focused blocks left outside the frame. It prefers `chrome-headless-shell` (on `PATH` or in the Playwright or Puppeteer cache), because full Chrome can hang in headless mode while another Chrome is running. `OUT.html#step=N` opens step N directly, which also works for headless screenshots. In a browser console, `storyline.issues()` checks the view as it is after manual panning or zooming.

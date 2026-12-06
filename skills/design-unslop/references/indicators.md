# Design unslop indicator catalog

Use this catalog during full audits, high-stack routes, or targeted cleanup passes. Every entry is a diagnostic clue, not an unconditional ban. One indicator on its own is often fine; stacking several on one screen signals machine-generated design.

Items combine all 33 distinct indicators across Charles Liu's two-part series ("20 AI Design Slop Indicators" and "20 More AI Design Slop Indicators"), grouped into five layers.

---

## 1. Layout and container chrome

### 1.1 Everything in a card / bordered containers
- **Signal:** Every section, list item, or feature sits inside a bordered rounded box, often with nested cards inside cards (Gemini default).
- **Scanner key:** `card-wrapping-density` (+ visual inspection)
- **Keep when:** Items are genuinely distinct interactive objects (selectable plan tiers, draggable board items, heterogeneous dashboard widgets).
- **Replace with:** Open layout grouped by whitespace, alignment, typography hierarchy, or a single structural grid without enclosing borders.

### 1.2 Three icon cards in a row
- **Signal:** A 3-column horizontal row of identical bordered cards, each containing an icon at top, a 1 to 2 word bold title, and two sentences (most common tell; Build to Launch 120-site study).
- **Scanner key:** `three-icon-card-row` (+ visual inspection)
- **Keep when:** Exactly three genuinely peer items require parallel comparison in a product UI and the rest of the page uses varied structures.
- **Replace with:** An asymmetric 2-column split, a clean typographic list without card boxes, a compact feature table, or a real product screenshot with short annotations.

### 1.3 Squircles / rounded icon tiles
- **Signal:** Every heading or feature wears a small rounded-square tinted badge (`h-10 w-10 rounded-xl bg-accent/10`) framing a generic icon.
- **Scanner key:** `squircle-icon-tiles`
- **Keep when:** App-icon grids, integration directories, or product navigation where square thumbnails carry real brand marks.
- **Replace with:** Remove the wrapper tile and render the icon inline at text scale, or drop the decorative icon altogether when the heading carries the meaning.

### 1.4 Overusing eyebrows
- **Signal:** A small uppercase wide-tracked micro-label (`THE GAP`, `CAPABILITIES`, `HOW IT WORKS`) stamped above nearly every section headline (93% of AI pages; Contra Labs).
- **Scanner key:** `eyebrow-overuse`
- **Keep when:** Used sparingly (at most 1 eyebrow per 3 sections) to clarify a genuine category shift that the headline alone does not convey.
- **Replace with:** Delete the eyebrow and let the headline carry the section's topic.

### 1.5 Pills above the headline / tags and pills everywhere
- **Signal:** A rounded-full badge floating above the hero `<h1>` saying `"New"`, `"v2.4"`, or `"Now in beta"`, or clusters of decorative pill tags stamped under every item.
- **Scanner key:** `pill-above-headline` (+ visual check for tag clusters)
- **Keep when:** Interactive filter chips, real removable form tokens, or an actual release announcement where the badge links to real release notes.
- **Replace with:** Plain text links, a simple inline metadata line, or nothing above the `<h1>`.

### 1.6 Numbered sections
- **Signal:** Ornamental `01`, `02`, `03` or `i.`, `ii.`, `iii.` prefixes placed on unordered features, values, or cards (17% of AI pages; Contra Labs).
- **Scanner key:** `numbered-sections`
- **Keep when:** Strict sequential procedures, numbered legal clauses, or multi-step workflows where order is mandatory.
- **Replace with:** Plain descriptive headings (`Install`, `Configure`, `Deploy`) without numeric prefixes.

### 1.7 Arrows on every button
- **Signal:** Every CTA and secondary button appends `→` or `↗` (`Claude →, GPT ↗`; Contra Labs), even for in-page actions or form submits.
- **Scanner key:** `button-arrow-spam`
- **Keep when:** Direction carries meaning: pagination (`Next →`), external links (`↗` opening a new origin), or one primary directional CTA when other buttons stay plain.
- **Replace with:** Plain action verb labels (`Deploy agent`, `Read docs`) with no trailing arrow.

### 1.8 Sparkle icons
- **Signal:** Four-point sparkle icons (`Sparkles`, `WandSparkles`, `✨`) placed on buttons, badges, and headings, including non-AI controls (`Start for free ✨`).
- **Scanner key:** `sparkle-icons`
- **Keep when:** Marking a genuinely distinct AI-generation trigger inside an app where users must distinguish AI actions from deterministic actions.
- **Replace with:** No icon on primary text buttons, or a literal domain icon that names the actual action.

### 1.9 Colored left borders
- **Signal:** Thick 2px to 4px vertical accent bars (`border-l-4 border-amber-500`) on blockquotes, callouts, and cards (Claude's default callout look).
- **Scanner key:** `colored-left-border`
- **Keep when:** Semantic documentation alerts (warning/danger callouts where color pairs with a text label) or real Markdown blockquotes inside long-form prose.
- **Replace with:** Subtle surface tint, clean indentation, typographic scale change, or simple vertical spacing.

### 1.10 Overusing dividers
- **Signal:** Hairline `border-b` or `<hr>` rules drawn between every single row, list item, or stacked block.
- **Scanner key:** `divider-overuse`
- **Keep when:** Dense data tables, settings lists with aligned key-value controls, or scannable ledgers where rows need horizontal tracking.
- **Replace with:** Generous vertical spacing (`gap-*`), grouping related rows into 2 to 3 visual clusters, or subtle alternating row contrast.

---

## 2. Typography and micro-formatting

### 2.1 Instrument Serif
- **Signal:** `Instrument Serif` chosen as the default display serif across unrelated products (AI's go-to serif).
- **Scanner key:** `instrument-serif`
- **Keep when:** The existing brand identity explicitly specifies `Instrument Serif`.
- **Replace with:** A purposeful sans display font matching the domain, or a brand-appropriate serif chosen for the product's actual voice.

### 2.2 One italic word in the headline / excessive italics
- **Signal:** A headline sets exactly one word (often the last word or a buzzword) in italic or accent-colored italic (`Ship from the *shell.*`, `A better kind of *everyday.*`), appearing on roughly half of AI sites, or italics scattered across display lines.
- **Scanner key:** `headline-single-italic`
- **Keep when:** Authentic linguistic emphasis, titles of works, or an established editorial brand style used with restraint.
- **Replace with:** Uniform roman weight across the headline, letting word choice, scale, or layout carry emphasis.

### 2.3 Negative kerning
- **Signal:** Aggressive negative letter-spacing (`tracking-tighter`, `letter-spacing: -0.05em` or tighter) that makes display glyphs touch or collide.
- **Scanner key:** `negative-kerning`
- **Keep when:** Large display typefaces explicitly cut with wide default sidebearings where `-0.02em` to `-0.03em` improves optical rhythm without colliding glyphs.
- **Replace with:** `tracking-tight` (`-0.02em` to `-0.025em`) or normal tracking (`0`) with `leading-[1.05]` to `leading-[1.15]`.

### 2.4 Little dots between words (interpuncts)
- **Signal:** Middle dots (`·`) chaining metadata strips, footers, or subheads (`macOS · Linux · Windows · MIT licensed`).
- **Scanner key:** `interpunct-density`
- **Keep when:** A single compact pair of related metadata values (for example `Nov 24 · 4 min read`) in a feed or blog index.
- **Replace with:** Clean spacing/columns, line breaks, natural prose (`Available for macOS, Linux, and Windows`), or a compact list.

### 2.5 Excessive monospace fonts
- **Signal:** `font-mono` applied across navigation, subtitles, buttons, card titles, and marketing metadata on non-terminal interfaces.
- **Scanner key:** `excessive-mono`
- **Keep when:** Code snippets, CLI commands, API paths, logs, IDs, or tabular numeric columns (`tabular-nums`) in technical/financial UI.
- **Replace with:** The primary UI sans-serif font, using `tabular-nums` on proportional figures when alignment is the only goal.

### 2.6 ALL CAPS subtitles
- **Signal:** Secondary lines, subheads, or slogans rendered in `UPPERCASE` (`SPECIALTY COFFEE, EVERYDAY MAGIC`), slowing reading speed and mimicking generic templates.
- **Scanner key:** `all-caps-subtitles`
- **Keep when:** Very short 1 to 2 word table column headers or compact status tokens where uppercase improves scan alignment.
- **Replace with:** Sentence case with clear size, weight, or color hierarchy.

### 2.7 Code breadcrumbs
- **Signal:** Section labels styled like source-code comments (`// data products`, `/* architecture */`) in visible UI text.
- **Scanner key:** `code-breadcrumbs`
- **Keep when:** Inside actual code blocks or an explicit IDE/terminal emulation where syntax highlighting is functional.
- **Replace with:** Plain language headings without comment syntax.

### 2.8 Periods in titles
- **Signal:** Display headings and feature titles ending with a period (`Plans first. Acts second.`, `Diff-first, always.`).
- **Scanner key:** `periods-in-titles`
- **Keep when:** A multi-sentence editorial deck or an explicit brand house style applied consistently.
- **Replace with:** Concise titles without trailing punctuation (`Plan before editing`, `Review diffs locally`).

### 2.9 Multiple color shades and opacities on body text
- **Signal:** Alternating sentences or spans within one paragraph dimmed to different gray opacities (`text-white/40` next to `text-white/80`) to simulate hierarchy or "editorial" contrast.
- **Scanner key:** `multi-opacity-text`
- **Keep when:** Clearly distinct roles (primary value vs secondary helper caption), provided every text layer still passes WCAG AA contrast (>= 4.5:1).
- **Replace with:** One high-contrast body color for continuous reading; use structure or concise wording instead of dimming half the sentence.

---

## 3. Color, light, and surface atmosphere

### 3.1 Cream backgrounds
- **Signal:** Default warm off-white paper canvas (`#F4F1EA`, `#F5F1EA`, `#F7F5F1`) paired with espresso ink and terracotta/brass accents across unrelated brands.
- **Scanner key:** `cream-background`
- **Keep when:** The brand identity explicitly calls for warm paper tones and the rest of the palette and typography are original.
- **Replace with:** A deliberate surface system tied to the domain (cool neutral stone/slate, crisp off-white `#FAFAFA` with tinted neutrals, dark slate, or a brand-grounded palette).

### 3.2 Blurry glows behind the hero
- **Signal:** Giant blurred radial blobs (`blur-3xl` cyan, green, or violet gradients) floating behind centered hero text with no physical light source.
- **Scanner key:** `blurry-hero-glow` (+ visual inspection)
- **Keep when:** Deliberate art direction where light reflects off a real visual object or product surface in the composition.
- **Replace with:** Clean solid or subtly textured background, real photography, or strong typographic/grid contrast.

### 3.3 Gradient backgrounds
- **Signal:** Saturated purple-to-blue or indigo-to-violet gradient banners and CTA sections (`from-purple-600 to-blue-600`).
- **Scanner key:** `gradient-background`
- **Keep when:** The brand palette genuinely owns those hues and uses restrained gradients with verified contrast.
- **Replace with:** A solid surface using the locked page palette (inverted neutral block or muted brand surface) with a clear single accent.

### 3.4 Pulsing green dots
- **Signal:** Animated green dots (`animate-pulse` / `animate-ping` on `bg-green-500` or `bg-emerald-500`) beside decorative text (`CONSTELLATION 48/48 NOMINAL`, `"Available now"`, `"System live"`) that is not wired to real telemetry.
- **Scanner key:** `pulsing-green-dot`
- **Keep when:** Backed by live health/connection telemetry in a product UI, paired with non-color status text, and respecting `prefers-reduced-motion`.
- **Replace with:** Remove fake live indicators completely; for static availability text, use plain text without a pulsing dot.

---

## 4. UI copy and data truth

### 4.1 The word `quiet`
- **Signal:** Marketing headings and microcopy leaning on `"quiet"` or `"quietly"` (`Four quiet rules`, `Quietly in use at...`, `A quiet interface`) as a shortcut for sophistication (Claude favourite).
- **Scanner key:** `ui-copy-quiet`
- **Keep when:** Literal acoustic or notification-muting features (`Quiet hours`, `Quiet fan mode`).
- **Replace with:** State the concrete trait (`Four design constraints`, `Used by`, `Zero notification noise`).

### 4.2 The word `real`
- **Signal:** Filler intensifier `"real"` in headlines across models (`for people who do the real work`, `built for real teams`, `real speed`).
- **Scanner key:** `ui-copy-real`
- **Keep when:** Distinguishing genuine technical states (`real-time sync`, `real DOM`, `real numbers`).
- **Replace with:** Name the actual user, task, or benchmark (`for backend engineers`, `sub-50ms query response`).

### 4.3 Made-up stats
- **Signal:** Unmeasured, hyper-round, or suspiciously pristine metric cards (`99.99%` uptime SLA, `12B+` agent steps/month, `10x faster`, `50,000+ teams`).
- **Scanner key:** `made-up-stats` (+ `placeholder-artifact` for Lorem/Acme/Jane Doe)
- **Keep when:** Backed by real, verifiable product data or explicitly labeled as sample/demo data in a fixture.
- **Replace with:** Real measured metrics with context, or remove the stat band and show concrete product capability instead.

### 4.4 Two-word sentences
- **Signal:** Clipped, staccato 2-word period-separated slogans (`One gateway. Every agent.`, `Write once. Run everywhere.`, `Less noise. More signal.`) used as hero or section headings (GPT favourite; Contra Labs).
- **Scanner key:** `two-word-period-headline`
- **Keep when:** A single memorable brand tagline authored intentionally by the user.
- **Replace with:** One clear, specific sentence or phrase stating what the product actually does.

### 4.5 Verbose, redundant UI text
- **Signal:** Multi-paragraph founder stories, repetitive feature blurbs, or filler explanations stuffed into cards and landing sections where users scan rather than read.
- **Scanner key:** `visual-only` (pair with `unslop` for prose rewrites)
- **Keep when:** Long-form documentation, case studies, or editorial articles where depth is the point.
- **Replace with:** Cut to the concrete mechanism or user outcome; keep section subtext short and non-repetitive.

---

## 5. Motion and decorative graphics

### 5.1 Sections fading on scroll
- **Signal:** Every section and card wrapped in `whileInView` / `IntersectionObserver` slide-up + fade-in transitions (`opacity: 0, y: 24 -> opacity: 1, y: 0`), repeating down the entire page.
- **Scanner key:** `scroll-fade-repeat`
- **Keep when:** Used once or twice on a deliberate storytelling reveal, while keeping content immediately readable and honoring `prefers-reduced-motion`.
- **Replace with:** Render sections immediately visible (no scroll-gated opacity hides), reserving animation for state changes and direct user feedback.

### 5.2 Dithering
- **Signal:** Halftone or Bayer dot-matrix dithered illustrations/backgrounds inserted as a generic "indie tech" aesthetic filler.
- **Scanner key:** `dither-or-ascii-graphic` (+ visual inspection for raster assets)
- **Keep when:** Cohesive retro-print or e-ink brand direction supported by the user's brief or reference.
- **Replace with:** Real product visuals, crisp photography, clean vector diagrams that communicate actual structure, or deliberate whitespace.

### 5.3 ASCII images
- **Signal:** Decorative `<pre>` blocks or canvas grids rendering globes, radars, or abstract shapes out of dots and ASCII characters.
- **Scanner key:** `dither-or-ascii-graphic` (+ visual inspection)
- **Keep when:** Actual CLI output previews or terminal-native products where ASCII art is part of the real tool.
- **Replace with:** Real CLI output showing an actual command and response, a real screenshot, or clean layout space.

### 5.4 Over-the-top detailed fake UI
- **Signal:** Hyper-busy hand-coded fake dashboards, trading terminals, or mock telemetry panels jammed into a hero with invented charts and fake tables.
- **Scanner key:** `visual-only`
- **Keep when:** A real screenshot of the actual shipped product or a live interactive component backed by real behavior.
- **Replace with:** An authentic screenshot/recording of the real app, a focused single-interaction preview, or drop the mockup in favor of concise explanation.

### 5.5 Overly detailed diagrams
- **Signal:** Dense multi-layer box-and-arrow "control plane" diagrams crammed with tiny sub-labels (`Orchestrator`, `Policy Engine`, `Observability`, 12 nested nodes) that look technical without teaching anything.
- **Scanner key:** `visual-only`
- **Keep when:** Accurate architecture documentation where every node maps to a real system component the reader needs to understand.
- **Replace with:** A simplified 3 to 5 node diagram showing only the real data flow that supports the section's claim.

---

## Contexts that override the default

- **Established design systems:** Match the repository's existing tokens, components, and brand choices even if one item appears above.
- **Product UI affordances:** Cards, dividers, monospace numbers, and live status dots often solve real usability problems in dense apps; preserve them when they serve the task.
- **User-supplied references:** When the user provides a visual reference that intentionally uses cream surfaces, serif typography, or numbered editorial layouts, honor that direction while still removing unrelated stacked AI clichés.
- **Accessibility constraints:** Never remove borders, labels, contrast, or static text cues if doing so weakens WCAG 2.2 compliance.

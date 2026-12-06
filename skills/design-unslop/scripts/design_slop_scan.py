#!/usr/bin/env python3
"""Static AI design-slop scanner for the design-unslop skill.

Detects code-visible indicators from references/indicators.md across web UI
source files (.tsx, .jsx, .html, .css, .scss, .vue, .svelte, .astro).

It is a detector, not a judge: one indicator on its own is often fine; a route
stacking many of them signals AI-generated design slop. Every finding is
evidence to inspect in context, never a target of zero.

Severity tiers:
- TELL: unambiguous placeholder artifacts (Lorem ipsum, Acme Corp, Jane/John Doe).
- CANDIDATE: code-visible design or UI-copy indicators from references/indicators.md.
- STACK: file-level or combined route-level cluster summary when multiple
  distinct indicator categories stack together (3-5 MODERATE, 6+ HIGH).

Usage:
  python3 design_slop_scan.py TARGET [TARGET ...]
  python3 design_slop_scan.py --json TARGET [TARGET ...]
  python3 design_slop_scan.py -             (read HTML/JSX from stdin)

Requires Python 3.11+.
Exit codes: 0 scan completed (advisory), 2 usage or read error.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


DEFAULT_EXTENSIONS = frozenset(
    {".tsx", ".jsx", ".html", ".htm", ".css", ".scss", ".vue", ".svelte", ".astro"}
)
SKIP_DIRS = frozenset(
    {
        "node_modules",
        ".git",
        ".next",
        ".nuxt",
        ".svelte-kit",
        ".astro",
        "dist",
        "build",
        "out",
        "coverage",
        "__pycache__",
        ".venv",
        "venv",
        ".cache",
    }
)
SKIP_FILE_RE = re.compile(
    r"(?:\.min\.(?:css|js)|\.d\.ts|\.(?:test|spec|stories)\.[a-z]+)$", re.IGNORECASE
)
MAX_EXAMPLES_PER_CATEGORY = 5


class Severity(StrEnum):
    TELL = "TELL"
    CANDIDATE = "CANDIDATE"
    STACK = "STACK"


@dataclass(frozen=True, slots=True)
class Finding:
    line: int  # 0 means file-level or route-level summary
    severity: Severity
    category: str
    excerpt: str
    col: int = 0


@dataclass(slots=True)
class FileReport:
    path: str
    findings: list[Finding] = field(default_factory=list)
    metrics: dict[str, int] = field(default_factory=dict)

    @property
    def indicator_categories(self) -> set[str]:
        return {
            f.category
            for f in self.findings
            if f.severity in (Severity.CANDIDATE, Severity.TELL)
        }


# --- Line-number helpers ----------------------------------------------------


def _line_offsets(text: str) -> list[int]:
    offsets = [0]
    for idx, ch in enumerate(text):
        if ch == "\n":
            offsets.append(idx + 1)
    return offsets


def _pos_to_line_col(offsets: list[int], pos: int) -> tuple[int, int]:
    line_idx = bisect_right(offsets, pos) - 1
    return line_idx + 1, (pos - offsets[line_idx]) + 1


def _clean_excerpt(text: str, limit: int = 96) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= limit:
        return compact
    return compact[: limit - 3] + "..."


# --- Comment stripping (line-preserving) ------------------------------------


def _blank_preserving_newlines(segment: str) -> str:
    return "".join("\n" if ch == "\n" else " " for ch in segment)


def strip_comments(text: str, ext: str) -> str:
    """Replace source comments with spaces while preserving line numbers."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str: str | None = None
    is_css = ext in {".css", ".scss"}
    is_html = ext in {".html", ".htm"}

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if in_str is not None:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
            continue

        # HTML comment <!-- ... -->
        if not is_css and text.startswith("<!--", i):
            end = text.find("-->", i + 4)
            end = n if end == -1 else end + 3
            out.append(_blank_preserving_newlines(text[i:end]))
            i = end
            continue

        # Block comment /* ... */
        if not is_html and ch == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            end = n if end == -1 else end + 2
            out.append(_blank_preserving_newlines(text[i:end]))
            i = end
            continue

        # Line comment // ... (avoid URLs like https:// and JSX text like >// label)
        if not is_html and ch == "/" and nxt == "/":
            prev = text[i - 1] if i > 0 else "\n"
            line_start = text.rfind("\n", 0, i) + 1
            prefix = text[line_start:i]
            is_code_comment = (
                prefix.strip() == ""
                or prev in ";{}()"
                or (prev in " \t" and not prefix.rstrip().endswith((":", ">")))
            )
            if is_code_comment:
                end = text.find("\n", i + 2)
                end = n if end == -1 else end
                out.append(_blank_preserving_newlines(text[i:end]))
                i = end
                continue

        if ch in ('"', "'", "`") and not is_html:
            # Avoid treating apostrophes inside JSX text ("don't") as string starts
            if ch == "'" and i > 0 and text[i - 1].isalpha():
                out.append(ch)
                i += 1
                continue
            in_str = ch
            out.append(ch)
            i += 1
            continue

        out.append(ch)
        i += 1

    return "".join(out)


# --- Visible text extraction ------------------------------------------------

STYLE_SCRIPT_RE = re.compile(
    r"<(script|style)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL
)
TAG_TEXT_RE = re.compile(r">([^<>{]+)<")
COPY_PROP_RE = re.compile(
    r"""(?:\b(?:title|subtitle|headline|heading|subhead|eyebrow|kicker|label|"""
    r"""description|desc|body|copy|text|quote|tagline|cta|badge|pill|stat|"""
    r"""metric|value|step|author|company|role|placeholder)\b\s*[:=]\s*)"""
    r"""(?:"([^"\n]{2,240})"|'([^'\n]{2,240})'|`([^`\n]{2,240})`)""",
    re.IGNORECASE,
)


def extract_visible_segments(code: str, ext: str) -> list[tuple[int, str]]:
    """Return (char_offset, text) pairs of likely user-visible UI strings."""
    if ext in {".css", ".scss"}:
        return []
    masked = STYLE_SCRIPT_RE.sub(lambda m: _blank_preserving_newlines(m.group(0)), code)
    segments: list[tuple[int, str]] = []
    for match in TAG_TEXT_RE.finditer(masked):
        raw = match.group(1)
        if raw.strip():
            segments.append((match.start(1), raw))
    for match in COPY_PROP_RE.finditer(masked):
        for group_idx in (1, 2, 3):
            val = match.group(group_idx)
            if val and val.strip():
                segments.append((match.start(group_idx), val))
                break
    return segments


# --- Compiled detector patterns ---------------------------------------------

PLACEHOLDER_RE = re.compile(
    r"\b(?:lorem\s+ipsum|acme\s+(?:corp|inc|co)\b|jane\s+doe|john\s+doe)\b",
    re.IGNORECASE,
)
INSTRUMENT_SERIF_RE = re.compile(
    r"\bInstrument[\s_-]Serif\b", re.IGNORECASE
)
CREAM_HEX_RE = re.compile(
    r"#(?:f4f1ea|f5f1ea|f7f5f1|fbf8f1|efeae0|ece6db|faf7f1|e8dfcb|"
    r"f6f3ec|f8f5ef|f3efe6|f5f2eb|f9f6f0|f5f0e6|f3efe8|faf8f5)\b",
    re.IGNORECASE,
)
SPARKLE_RE = re.compile(
    r"(?:<\s*(?:Sparkles?|WandSparkles|Wand2|MagicWand|SparklesIcon)\b|✨|&#10024;|\\u2728)"
)
COLORED_LEFT_BORDER_RE = re.compile(
    r"(?:\bborder-l-(?:2|4|8|\[[2-8]px\])\b|\bborder-left\s*:\s*[2-6]px\s+solid\b)",
    re.IGNORECASE,
)
NEGATIVE_KERNING_RE = re.compile(
    r"(?:\btracking-tighter\b|\btracking-\[-0\.0[4-9]em\]|\btracking-\[-0\.[1-9]\d*em\]|"
    r"letter-spacing\s*:\s*-0\.0[4-9]em|letter-spacing\s*:\s*-[1-9](?:\.\d+)?px)",
    re.IGNORECASE,
)
PURPLE_BLUE_GRADIENT_RE = re.compile(
    r"(?:\bfrom-(?:purple|violet|indigo)-\d{2,3}\b[^\n\"'`]{0,120}\bto-(?:blue|indigo|purple|violet|fuchsia|pink)-\d{2,3}\b|"
    r"\bfrom-(?:blue|cyan)-\d{2,3}\b[^\n\"'`]{0,120}\bto-(?:purple|violet|indigo|fuchsia)-\d{2,3}\b|"
    r"linear-gradient\([^)]{0,160}(?:#(?:6366f1|7c3aed|8b5cf6|a855f7|4f46e5)[^)]{0,80}#(?:2563eb|3b82f6|06b6d4|6366f1|a855f7)))",
    re.IGNORECASE,
)
BLUR_GLOW_RE = re.compile(
    r"(?:\bblur-(?:2xl|3xl|\[(?:[4-9]\d|\d{3,})px\])\b|filter\s*:\s*blur\((?:[4-9]\d|\d{3,})px\))",
    re.IGNORECASE,
)
GLOW_CONTEXT_RE = re.compile(
    r"(?:radial-gradient|bg-gradient|pointer-events-none|absolute|rounded-full|glow|aura|orb)",
    re.IGNORECASE,
)
PULSING_DOT_TAG_RE = re.compile(r"<[^>]{0,400}\banimate-(?:pulse|ping)\b[^>]{0,400}>", re.DOTALL)
GREEN_DOT_RE = re.compile(
    r"(?:\bbg-(?:green|emerald|lime)-\d{2,3}\b|(?:#22c55e|#10b981|#4ade80|#34d399))",
    re.IGNORECASE,
)
EYEBROW_TAG_RE = re.compile(
    r"""<(?:span|p|div|small|label)\b[^>]{0,360}"""
    r"""(?:\buppercase\b[^>]{0,220}\btracking-(?:wide|wider|widest|\[0\.[1-9])|"""
    r"""\btracking-(?:wide|wider|widest|\[0\.[1-9])[^>]{0,220}\buppercase\b|"""
    r"""\beyebrow\b)[^>]*>""",
    re.IGNORECASE | re.DOTALL,
)
EYEBROW_CSS_RE = re.compile(
    r"\.[a-z0-9_-]*eyebrow[a-z0-9_-]*\s*\{", re.IGNORECASE
)
SECTION_TAG_RE = re.compile(r"<section\b", re.IGNORECASE)
BUTTON_ELEMENT_RE = re.compile(
    r"<(button|Button|a)\b([^>]*)>(.*?)</\1>", re.IGNORECASE | re.DOTALL
)
BUTTON_LINK_STYLE_RE = re.compile(
    r"(?:\b(?:btn|button|cta|inline-flex|rounded|px-\d|py-\d|bg-|border)\b)",
    re.IGNORECASE,
)
ARROW_INSIDE_RE = re.compile(
    r"(?:→|↗|&rarr;|&#8594;|\\u219[27]|<\s*(?:ArrowRight|ArrowUpRight|MoveRight|ChevronRight|ArrowRightIcon|ArrowUpRightIcon)\b)"
)
HEADING_RE = re.compile(r"<(h[1-3])\b([^>]*)>(.*?)</\1>", re.IGNORECASE | re.DOTALL)
H1_OPEN_RE = re.compile(r"<h1\b", re.IGNORECASE)
INLINE_ITALIC_RE = re.compile(
    r"(?:<(?:em|i)\b[^>]*>[^<]{1,40}</(?:em|i)>|<span\b[^>]*\bitalic\b[^>]*>[^<]{1,40}</span>)",
    re.IGNORECASE,
)
HTML_TAG_STRIP_RE = re.compile(r"<[^>]+>")
TWO_WORD_SENTENCES_RE = re.compile(
    r"^\s*(?:[A-Za-z0-9'’-]+(?:\s+[A-Za-z0-9'’-]+){0,2}\.\s+){1,2}"
    r"[A-Za-z0-9'’-]+(?:\s+[A-Za-z0-9'’-]+){0,2}\.\s*$"
)
TITLE_TRAILING_PERIOD_RE = re.compile(r"[A-Za-z0-9]\.$")
TITLE_ABBREV_RE = re.compile(r"\b(?:Inc|Ltd|Co|Corp|Dr|Mr|Ms|Jr|Sr|v\d+)\.$", re.IGNORECASE)
INTERPUNCT_RE = re.compile(r"(?:·|&middot;|&#183;|\\u00b7)")
QUIET_WORD_RE = re.compile(r"\bquiet(?:ly)?\b", re.IGNORECASE)
REAL_PHRASE_RE = re.compile(
    r"\breal(?!-?time\b)\s+"
    r"(?:work|world|teams?|people|users?|results?|speed|craft|problems?|production|"
    r"engineers?|builders?|designers?|outcomes?|impact|value|power|change|data|life|stories)\b",
    re.IGNORECASE,
)
REAL_HEADING_WORD_RE = re.compile(r"\breal(?!-?time\b)\b", re.IGNORECASE)
NUMBERED_MARKER_RE = re.compile(
    r"^\s*(?:(0[1-9])(?:\s*[./·:-]?\s*(?:[A-Za-z]|$))|((?:i|ii|iii|iv|v|vi)\.)(?:\s|$))",
    re.IGNORECASE,
)
MADE_UP_STAT_RE = re.compile(
    r"(?:\b99\.99\d?%(?!\w)|\b\d+(?:\.\d+)?[BMK]\+(?!\w)|\b10x\s+(?:faster|more|better)\b)",
    re.IGNORECASE,
)
BORDERED_CARD_RE = re.compile(
    r"<(?:div|article|li|Card)\b[^>]{0,360}"
    r"(?:\bborder\b[^>]{0,220}\brounded-(?:md|lg|xl|2xl|3xl)|"
    r"\brounded-(?:md|lg|xl|2xl|3xl)[^>]{0,220}\bborder\b)[^>]*>",
    re.IGNORECASE | re.DOTALL,
)
GRID_3_RE = re.compile(r"(?:\bgrid-cols-3\b|repeat\(\s*3\s*,)", re.IGNORECASE)
SQUIRCLE_TILE_RE = re.compile(
    r"<(?:div|span)\b[^>]{0,320}"
    r"(?:\b(?:size|h)-(?:8|9|10|11|12)\b[^>]{0,200}\brounded-(?:lg|xl|2xl|\[)|"
    r"\brounded-(?:lg|xl|2xl|\[)[^>]{0,200}\b(?:size|h)-(?:8|9|10|11|12)\b)[^>]*>",
    re.IGNORECASE | re.DOTALL,
)
PILL_ELEMENT_RE = re.compile(
    r"<(?:span|div|p|a|Badge)\b[^>]{0,260}\brounded-full\b[^>]*>(.*?)</(?:span|div|p|a|Badge)>",
    re.IGNORECASE | re.DOTALL,
)
PILL_SLOP_TEXT_RE = re.compile(
    r"(?:\bv\d+\.\d+|\b(?:new|beta|alpha|live|introducing|early\s+access|now\s+available|preview)\b|→|↗|✨)",
    re.IGNORECASE,
)
SCROLL_FADE_RE = re.compile(
    r"(?:\bwhileInView\b|\buseInView\b|\bdata-aos\b|\bScrollTrigger\b)",
)
DIVIDE_Y_RE = re.compile(r"\bdivide-y\b")
HR_OR_ROW_BORDER_RE = re.compile(r"(?:<hr\b|\bborder-b\b)", re.IGNORECASE)
MULTI_OPACITY_RE = re.compile(
    r"\b(?:text-(?:white|black|foreground|slate|zinc|neutral|gray|stone)(?:-\d+)?/(?:[2-7]\d)|opacity-[3-7]0)\b"
)
CODE_BREADCRUMB_TAG_RE = re.compile(
    r"<(?:span|p|div|small|label|h[1-6]|dt)\b[^>]*>\s*(//\s*[A-Za-z0-9][^<\n]{1,60})\s*</",
    re.IGNORECASE,
)
CODE_BREADCRUMB_PROP_RE = re.compile(
    r"""\b(?:eyebrow|kicker|label|title|heading|subtitle)\b\s*[:=]\s*["'`](//\s*[A-Za-z0-9][^"'`\n]{1,60})["'`]""",
    re.IGNORECASE,
)
FONT_MONO_RE = re.compile(r"(?:\bfont-mono\b|font-family\s*:[^;\n]*monospace)", re.IGNORECASE)
CODE_TAG_LINE_RE = re.compile(r"<(?:code|pre|kbd|samp)\b", re.IGNORECASE)
ALL_CAPS_TAG_RE = re.compile(
    r"<(h[2-4]|p)\b([^>]{0,300}\buppercase\b[^>]*)>(.*?)</\1>",
    re.IGNORECASE | re.DOTALL,
)
MICRO_TEXT_RE = re.compile(r"\b(?:text-\[?(?:9|10|11)px\]?|text-xs)\b")
ALL_CAPS_WORDS_RE = re.compile(r"^[A-Z0-9][A-Z0-9\s,&·•./:'’-]{10,}$")
DITHER_RE = re.compile(
    r"(?:\b(?:bayer|dither(?:ed|ing)?|halftone)\b|radial-gradient\([^)]{0,120}\b1px,\s*transparent\b)",
    re.IGNORECASE,
)
ASCII_PRE_RE = re.compile(r"<pre\b[^>]*>(.*?)</pre>", re.IGNORECASE | re.DOTALL)
ASCII_ART_LINE_RE = re.compile(r"^\s*[░▒▓█·•.:*+#=\-\\/|_]{10,}\s*$")


# --- Core file scanner ------------------------------------------------------


def scan_text(text: str, path: str, ext: str) -> FileReport:
    report = FileReport(path=path)
    offsets = _line_offsets(text)
    code = strip_comments(text, ext)
    visible = extract_visible_segments(code, ext)
    lines = code.splitlines()

    def add(pos: int, severity: Severity, category: str, excerpt: str) -> None:
        line, col = _pos_to_line_col(offsets, pos)
        report.findings.append(
            Finding(line=line, severity=severity, category=category, excerpt=_clean_excerpt(excerpt), col=col)
        )

    # 1. Placeholder artifacts (TELL)
    for seg_pos, seg_text in visible:
        for m in PLACEHOLDER_RE.finditer(seg_text):
            add(seg_pos + m.start(), Severity.TELL, "placeholder-artifact", m.group(0))

    # 2. Instrument Serif
    for m in INSTRUMENT_SERIF_RE.finditer(code):
        add(m.start(), Severity.CANDIDATE, "instrument-serif", m.group(0))

    # 3. Cream backgrounds (#F4F1EA etc.)
    for m in CREAM_HEX_RE.finditer(code):
        add(m.start(), Severity.CANDIDATE, "cream-background", m.group(0))

    # 4. Sparkle icons
    for m in SPARKLE_RE.finditer(code):
        add(m.start(), Severity.CANDIDATE, "sparkle-icons", m.group(0))

    # 5. Colored left borders
    for m in COLORED_LEFT_BORDER_RE.finditer(code):
        add(m.start(), Severity.CANDIDATE, "colored-left-border", m.group(0))

    # 6. Negative kerning
    for m in NEGATIVE_KERNING_RE.finditer(code):
        add(m.start(), Severity.CANDIDATE, "negative-kerning", m.group(0))

    # 7. Purple-to-blue gradient backgrounds
    for m in PURPLE_BLUE_GRADIENT_RE.finditer(code):
        add(m.start(), Severity.CANDIDATE, "gradient-background", m.group(0))

    # 8. Blurry hero glows
    for m in BLUR_GLOW_RE.finditer(code):
        win_start = max(0, m.start() - 180)
        win_end = min(len(code), m.end() + 180)
        if GLOW_CONTEXT_RE.search(code[win_start:win_end]):
            add(m.start(), Severity.CANDIDATE, "blurry-hero-glow", m.group(0))

    # 9. Pulsing green dots
    for m in PULSING_DOT_TAG_RE.finditer(code):
        tag = m.group(0)
        if GREEN_DOT_RE.search(tag):
            add(m.start(), Severity.CANDIDATE, "pulsing-green-dot", tag)

    # 10. Eyebrows vs sections
    eyebrow_hits = list(EYEBROW_TAG_RE.finditer(code)) + list(EYEBROW_CSS_RE.finditer(code))
    section_count = len(SECTION_TAG_RE.findall(code))
    report.metrics["eyebrows"] = len(eyebrow_hits)
    report.metrics["sections"] = section_count
    if len(eyebrow_hits) >= 2:
        for m in eyebrow_hits:
            add(m.start(), Severity.CANDIDATE, "eyebrow-overuse", m.group(0))

    # 11. Buttons with arrows
    total_buttons = 0
    arrow_button_hits: list[tuple[int, str]] = []
    for m in BUTTON_ELEMENT_RE.finditer(code):
        tag_name = m.group(1).lower()
        attrs = m.group(2)
        body = m.group(3)
        if tag_name == "a" and not BUTTON_LINK_STYLE_RE.search(attrs):
            continue
        total_buttons += 1
        if ARROW_INSIDE_RE.search(body):
            label = HTML_TAG_STRIP_RE.sub(" ", body).strip() or m.group(0)
            arrow_button_hits.append((m.start(), label))
    report.metrics["buttons"] = total_buttons
    report.metrics["arrow_buttons"] = len(arrow_button_hits)
    if len(arrow_button_hits) >= 2 and (
        len(arrow_button_hits) >= 3 or (total_buttons > 0 and len(arrow_button_hits) / total_buttons >= 0.5)
    ):
        for pos, label in arrow_button_hits:
            add(pos, Severity.CANDIDATE, "button-arrow-spam", label)

    # 12. Headings: single italic word, two-word period headlines, periods in titles, "real"
    period_headings: list[tuple[int, str]] = []
    for m in HEADING_RE.finditer(code):
        tag_name = m.group(1).lower()
        body = m.group(3)
        plain = re.sub(r"\s+", " ", HTML_TAG_STRIP_RE.sub(" ", body)).strip()

        if tag_name in ("h1", "h2") and INLINE_ITALIC_RE.search(body):
            # Confirm there is non-italic text alongside the italic span
            stripped_italic = INLINE_ITALIC_RE.sub("", body)
            if re.search(r"[A-Za-z]{2,}", HTML_TAG_STRIP_RE.sub("", stripped_italic)):
                add(m.start(), Severity.CANDIDATE, "headline-single-italic", plain)

        if plain and TWO_WORD_SENTENCES_RE.match(plain):
            add(m.start(), Severity.CANDIDATE, "two-word-period-headline", plain)
        elif plain and TITLE_TRAILING_PERIOD_RE.search(plain) and not TITLE_ABBREV_RE.search(plain) and not plain.endswith("..."):
            period_headings.append((m.start(), plain))

        if plain and REAL_HEADING_WORD_RE.search(plain):
            add(m.start(), Severity.CANDIDATE, "ui-copy-real", plain)

    report.metrics["period_headings"] = len(period_headings)
    if len(period_headings) >= 2:
        for pos, plain in period_headings:
            add(pos, Severity.CANDIDATE, "periods-in-titles", plain)

    # 13. Pill above the headline (<h1>)
    h1_match = H1_OPEN_RE.search(code)
    if h1_match:
        h1_line, _ = _pos_to_line_col(offsets, h1_match.start())
        for m in PILL_ELEMENT_RE.finditer(code, 0, h1_match.start()):
            pill_line, _ = _pos_to_line_col(offsets, m.start())
            if 0 < h1_line - pill_line <= 25:
                pill_text = re.sub(r"\s+", " ", HTML_TAG_STRIP_RE.sub(" ", m.group(1))).strip()
                if pill_text and (len(pill_text) <= 60 and PILL_SLOP_TEXT_RE.search(pill_text)):
                    add(m.start(), Severity.CANDIDATE, "pill-above-headline", pill_text)
                    break

    # 14. Visible-text checks: interpuncts, quiet, real, numbered sections, made-up stats
    interpunct_total = 0
    numbered_hits: list[tuple[int, str, str]] = []
    seen_quiet_lines: set[int] = set()
    seen_real_lines: set[int] = {
        f.line for f in report.findings if f.category == "ui-copy-real"
    }

    for seg_pos, seg_text in visible:
        # Interpuncts
        dots = list(INTERPUNCT_RE.finditer(seg_text))
        interpunct_total += len(dots)
        if len(dots) >= 2:
            add(seg_pos, Severity.CANDIDATE, "interpunct-density", seg_text)

        # The word "quiet"
        qm = QUIET_WORD_RE.search(seg_text)
        if qm:
            line_no, _ = _pos_to_line_col(offsets, seg_pos + qm.start())
            if line_no not in seen_quiet_lines:
                seen_quiet_lines.add(line_no)
                add(seg_pos + qm.start(), Severity.CANDIDATE, "ui-copy-quiet", seg_text)

        # The word "real" in marketing phrases
        rm = REAL_PHRASE_RE.search(seg_text)
        if rm:
            line_no, _ = _pos_to_line_col(offsets, seg_pos + rm.start())
            if line_no not in seen_real_lines:
                seen_real_lines.add(line_no)
                add(seg_pos + rm.start(), Severity.CANDIDATE, "ui-copy-real", seg_text)

        # Numbered section markers (01/02 or i./ii.)
        nm = NUMBERED_MARKER_RE.match(seg_text)
        if nm:
            token = (nm.group(1) or nm.group(2) or "").lower()
            if token and len(seg_text.strip()) <= 48:
                numbered_hits.append((seg_pos, token, seg_text))

        # Made-up stats
        sm = MADE_UP_STAT_RE.search(seg_text)
        if sm:
            add(seg_pos + sm.start(), Severity.CANDIDATE, "made-up-stats", seg_text)

    report.metrics["interpuncts"] = interpunct_total
    if interpunct_total >= 3 and not any(f.category == "interpunct-density" for f in report.findings):
        report.findings.append(
            Finding(
                line=0,
                severity=Severity.CANDIDATE,
                category="interpunct-density",
                excerpt=f"{interpunct_total} interpuncts across visible text",
            )
        )

    unique_numbers = {tok for _, tok, _ in numbered_hits}
    report.metrics["numbered_markers"] = len(unique_numbers)
    if len(unique_numbers) >= 2:
        for pos, _, excerpt in numbered_hits:
            add(pos, Severity.CANDIDATE, "numbered-sections", excerpt)

    # 15. Card wrapping density & three icon cards in a row
    card_hits = list(BORDERED_CARD_RE.finditer(code))
    report.metrics["bordered_cards"] = len(card_hits)
    if len(card_hits) >= 5:
        report.findings.append(
            Finding(
                line=0,
                severity=Severity.CANDIDATE,
                category="card-wrapping-density",
                excerpt=f"{len(card_hits)} bordered rounded containers in file",
            )
        )

    squircle_hits = list(SQUIRCLE_TILE_RE.finditer(code))
    report.metrics["squircle_tiles"] = len(squircle_hits)
    if len(squircle_hits) >= 3:
        for m in squircle_hits:
            add(m.start(), Severity.CANDIDATE, "squircle-icon-tiles", m.group(0))

    grid3_hits = list(GRID_3_RE.finditer(code))
    if grid3_hits and (len(card_hits) >= 2 or len(squircle_hits) >= 1 or re.search(r"<svg\b|Icon\b|lucide-react|phosphor", code)):
        for m in grid3_hits:
            add(m.start(), Severity.CANDIDATE, "three-icon-card-row", m.group(0))

    # 16. Scroll fade-up repetition
    scroll_hits = list(SCROLL_FADE_RE.finditer(code))
    report.metrics["scroll_fades"] = len(scroll_hits)
    if len(scroll_hits) >= 2:
        for m in scroll_hits:
            add(m.start(), Severity.CANDIDATE, "scroll-fade-repeat", m.group(0))

    # 17. Divider overuse
    divide_hits = list(DIVIDE_Y_RE.finditer(code))
    row_border_hits = list(HR_OR_ROW_BORDER_RE.finditer(code))
    report.metrics["divider_rows"] = len(row_border_hits)
    if divide_hits:
        for m in divide_hits:
            add(m.start(), Severity.CANDIDATE, "divider-overuse", m.group(0))
    elif len(row_border_hits) >= 4:
        report.findings.append(
            Finding(
                line=0,
                severity=Severity.CANDIDATE,
                category="divider-overuse",
                excerpt=f"{len(row_border_hits)} horizontal divider/border-b rules in file",
            )
        )

    # 18. Multi-opacity body text dimming
    opacity_hits = list(MULTI_OPACITY_RE.finditer(code))
    distinct_opacities = {m.group(0) for m in opacity_hits}
    if len(distinct_opacities) >= 2 and len(opacity_hits) >= 3:
        report.findings.append(
            Finding(
                line=0,
                severity=Severity.CANDIDATE,
                category="multi-opacity-text",
                excerpt=f"{len(opacity_hits)} dimmed text-opacity classes ({', '.join(sorted(distinct_opacities)[:4])})",
            )
        )

    # 19. Code breadcrumbs (run on original text so // inside JSX text isn't stripped)
    for m in CODE_BREADCRUMB_TAG_RE.finditer(text):
        add(m.start(1), Severity.CANDIDATE, "code-breadcrumbs", m.group(1))
    for m in CODE_BREADCRUMB_PROP_RE.finditer(text):
        add(m.start(1), Severity.CANDIDATE, "code-breadcrumbs", m.group(1))

    # 20. Excessive monospace outside code/pre blocks
    mono_positions: list[int] = []
    for idx, line in enumerate(lines):
        if CODE_TAG_LINE_RE.search(line):
            continue
        for m in FONT_MONO_RE.finditer(line):
            mono_positions.append(offsets[idx] + m.start())
    report.metrics["mono_uses"] = len(mono_positions)
    if len(mono_positions) >= 4:
        report.findings.append(
            Finding(
                line=0,
                severity=Severity.CANDIDATE,
                category="excessive-mono",
                excerpt=f"{len(mono_positions)} non-code monospace font usages",
            )
        )

    # 21. ALL CAPS subtitles
    for m in ALL_CAPS_TAG_RE.finditer(code):
        attrs = m.group(2)
        if MICRO_TEXT_RE.search(attrs):
            continue
        plain = re.sub(r"\s+", " ", HTML_TAG_STRIP_RE.sub(" ", m.group(3))).strip()
        if plain and len(plain.split()) >= 2:
            add(m.start(), Severity.CANDIDATE, "all-caps-subtitles", plain)
    for seg_pos, seg_text in visible:
        cleaned = seg_text.strip()
        if len(cleaned.split()) >= 3 and ALL_CAPS_WORDS_RE.match(cleaned):
            # Ignore pure technical constants like CONSTELLATION 48/48 NOMINAL only if already flagged? No, keep!
            add(seg_pos, Severity.CANDIDATE, "all-caps-subtitles", cleaned)

    # 22. Dithering or ASCII-art graphics
    for m in DITHER_RE.finditer(code):
        add(m.start(), Severity.CANDIDATE, "dither-or-ascii-graphic", m.group(0))
    for m in ASCII_PRE_RE.finditer(code):
        art_lines = [ln for ln in m.group(1).splitlines() if ASCII_ART_LINE_RE.match(ln)]
        if len(art_lines) >= 3:
            add(m.start(), Severity.CANDIDATE, "dither-or-ascii-graphic", f"<pre> ASCII/dot block ({len(art_lines)} lines)")

    # Sort findings by line, then category
    report.findings.sort(key=lambda f: (f.line, f.category, f.col))
    return report


# --- Route-level aggregation ------------------------------------------------


def stack_level(distinct_count: int) -> str:
    if distinct_count >= 6:
        return "HIGH"
    if distinct_count >= 3:
        return "MODERATE"
    return "LOW"


def aggregate_route(reports: list[FileReport]) -> tuple[set[str], list[Finding]]:
    """Combine per-file indicator categories and cross-file density ratios."""
    categories: set[str] = set()
    route_findings: list[Finding] = []
    totals: Counter[str] = Counter()

    for rep in reports:
        categories.update(rep.indicator_categories)
        for key, val in rep.metrics.items():
            totals[key] += val

    if len(reports) > 1:
        eyebrows = totals["eyebrows"]
        sections = max(totals["sections"], 1)
        if "eyebrow-overuse" not in categories and eyebrows >= 3 and eyebrows > math.ceil(sections / 3):
            categories.add("eyebrow-overuse")
            route_findings.append(
                Finding(
                    line=0,
                    severity=Severity.CANDIDATE,
                    category="eyebrow-overuse",
                    excerpt=f"{eyebrows} eyebrows across {totals['sections']} sections across scanned files",
                )
            )
        if "button-arrow-spam" not in categories and totals["arrow_buttons"] >= 3:
            categories.add("button-arrow-spam")
            route_findings.append(
                Finding(
                    line=0,
                    severity=Severity.CANDIDATE,
                    category="button-arrow-spam",
                    excerpt=f"{totals['arrow_buttons']}/{totals['buttons']} buttons carry arrows across scanned files",
                )
            )
        if "card-wrapping-density" not in categories and totals["bordered_cards"] >= 8:
            categories.add("card-wrapping-density")
            route_findings.append(
                Finding(
                    line=0,
                    severity=Severity.CANDIDATE,
                    category="card-wrapping-density",
                    excerpt=f"{totals['bordered_cards']} bordered containers across scanned files",
                )
            )
        if "scroll-fade-repeat" not in categories and totals["scroll_fades"] >= 3:
            categories.add("scroll-fade-repeat")
            route_findings.append(
                Finding(
                    line=0,
                    severity=Severity.CANDIDATE,
                    category="scroll-fade-repeat",
                    excerpt=f"{totals['scroll_fades']} scroll-triggered fade animations across scanned files",
                )
            )
        if "squircle-icon-tiles" not in categories and totals["squircle_tiles"] >= 4:
            categories.add("squircle-icon-tiles")
            route_findings.append(
                Finding(
                    line=0,
                    severity=Severity.CANDIDATE,
                    category="squircle-icon-tiles",
                    excerpt=f"{totals['squircle_tiles']} squircle icon tiles across scanned files",
                )
            )
        if "excessive-mono" not in categories and totals["mono_uses"] >= 6:
            categories.add("excessive-mono")
            route_findings.append(
                Finding(
                    line=0,
                    severity=Severity.CANDIDATE,
                    category="excessive-mono",
                    excerpt=f"{totals['mono_uses']} non-code monospace usages across scanned files",
                )
            )
        if "periods-in-titles" not in categories and totals["period_headings"] >= 2:
            categories.add("periods-in-titles")
            route_findings.append(
                Finding(
                    line=0,
                    severity=Severity.CANDIDATE,
                    category="periods-in-titles",
                    excerpt=f"{totals['period_headings']} period-terminated headings across scanned files",
                )
            )
        if "interpunct-density" not in categories and totals["interpuncts"] >= 4:
            categories.add("interpunct-density")
            route_findings.append(
                Finding(
                    line=0,
                    severity=Severity.CANDIDATE,
                    category="interpunct-density",
                    excerpt=f"{totals['interpuncts']} interpuncts across scanned files",
                )
            )

    level = stack_level(len(categories))
    if len(categories) >= 3:
        route_findings.append(
            Finding(
                line=0,
                severity=Severity.STACK,
                category="stacked-slop-cluster",
                excerpt=f"{level} stack: {len(categories)} distinct categories ({', '.join(sorted(categories))})",
            )
        )
    return categories, route_findings


# --- File collection & output formatting ------------------------------------


def collect_files(targets: list[str]) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()
    for raw in targets:
        p = Path(raw)
        if not p.exists():
            raise FileNotFoundError(f"Path not found: {raw}")
        if p.is_file():
            resolved = p.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if not child.is_file():
                    continue
                if any(part in SKIP_DIRS for part in child.parts):
                    continue
                if child.suffix.lower() not in DEFAULT_EXTENSIONS:
                    continue
                if SKIP_FILE_RE.search(child.name):
                    continue
                resolved = child.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    files.append(child)
    return files


def format_text_report(
    reports: list[FileReport], route_categories: set[str], route_findings: list[Finding]
) -> str:
    out: list[str] = []
    for rep in reports:
        cats = rep.indicator_categories
        level = stack_level(len(cats))
        out.append(f"== {rep.path} ({len(cats)} categories, stack: {level}) ==")
        if not rep.findings:
            out.append("  No static design-slop candidates found.")
            continue
        by_cat: dict[str, list[Finding]] = defaultdict(list)
        for f in rep.findings:
            by_cat[f.category].append(f)
        for cat in sorted(by_cat):
            items = by_cat[cat]
            for f in items[:MAX_EXAMPLES_PER_CATEGORY]:
                loc = f"L{f.line}:{f.col}" if f.line > 0 else "file"
                out.append(f"  [{f.severity}] {loc} {f.category}: {f.excerpt}")
            if len(items) > MAX_EXAMPLES_PER_CATEGORY:
                extra = len(items) - MAX_EXAMPLES_PER_CATEGORY
                out.append(f"  ... +{extra} more {cat} match(es)")

    if len(reports) > 1 or route_findings:
        level = stack_level(len(route_categories))
        out.append("")
        out.append(
            f"== Combined route summary ({len(reports)} files, "
            f"{len(route_categories)} distinct categories, stack: {level}) =="
        )
        for f in route_findings:
            out.append(f"  [{f.severity}] {f.category}: {f.excerpt}")
        if not route_findings:
            out.append(
                f"  Categories: {', '.join(sorted(route_categories)) or 'none'}"
            )
    return "\n".join(out)


def format_json_report(
    reports: list[FileReport], route_categories: set[str], route_findings: list[Finding]
) -> str:
    payload = {
        "files_scanned": len(reports),
        "route_stack_level": stack_level(len(route_categories)),
        "route_categories": sorted(route_categories),
        "route_findings": [
            {
                "severity": f.severity.value,
                "category": f.category,
                "excerpt": f.excerpt,
            }
            for f in route_findings
        ],
        "files": [
            {
                "path": rep.path,
                "stack_level": stack_level(len(rep.indicator_categories)),
                "categories": sorted(rep.indicator_categories),
                "metrics": rep.metrics,
                "findings": [
                    {
                        "line": f.line,
                        "col": f.col,
                        "severity": f.severity.value,
                        "category": f.category,
                        "excerpt": f.excerpt,
                    }
                    for f in rep.findings
                ],
            }
            for rep in reports
        ],
    }
    return json.dumps(payload, indent=2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Static AI design-slop detector (advisory evidence, exit 0 on scan completion)."
    )
    parser.add_argument(
        "targets",
        nargs="+",
        help="UI files, route directories, or '-' to read markup from stdin.",
    )
    parser.add_argument(
        "--json", action="store_true", help="Emit structured JSON output."
    )
    args = parser.parse_args(argv)

    reports: list[FileReport] = []
    try:
        if args.targets == ["-"]:
            text = sys.stdin.read()
            reports.append(scan_text(text, "<stdin>", ".tsx"))
        else:
            files = collect_files(args.targets)
            if not files:
                print("No supported UI source files found.", file=sys.stderr)
                return 0
            for path in files:
                text = path.read_text(encoding="utf-8", errors="replace")
                reports.append(scan_text(text, str(path), path.suffix.lower()))
    except (OSError, UnicodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    route_categories, route_findings = aggregate_route(reports)
    if args.json:
        print(format_json_report(reports, route_categories, route_findings))
    else:
        print(format_text_report(reports, route_categories, route_findings))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

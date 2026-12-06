#!/usr/bin/env python3
"""Validate a code-storyline spec and build a self-contained HTML page.

Usage:
  python3 build_storyline.py SPEC.json [-o OUT.html] [--render-check]
  python3 build_storyline.py SPEC.json --check

The builder copies code from source files by line range, character for
character, so the page shows the real text. It rejects an edge unless its
evidence is on exactly one shown line of the source block (or on the given
from_line) and its symbol links that evidence to the target block.

Exit codes: 0 valid or built; 1 spec errors or render-check issues;
2 usage or I/O error; 3 render check could not run.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "storyline.html"
DATA_SLOT = "__STORYLINE_DATA__"
TITLE_SLOT = "__STORYLINE_TITLE__"
EDGE_KINDS = ("call", "data", "type")
NOTE_SIDES = ("right", "left", "below", "above")
# A construction call can bind to its class's constructor block without a separate binding line, but only
# for these languages: (constructor names, construction syntax with {cls} for the class name).
# Languages whose constructors share the class name need no binding; anything else needs explicit binding.
CONSTRUCTORS = {
    "js": ({"constructor"}, r"\bnew\s+{cls}\b"),
    "py": ({"__init__", "__new__"}, r"(?<![\w$]){cls}\s*\("),
    "php": ({"__construct"}, r"\bnew\s+{cls}\b"),
    "rb": ({"initialize"}, r"(?<![\w$]){cls}\.new\b"),
    "swift": ({"init"}, r"(?<![\w$.]){cls}\s*\("),
}
LANG_FAMILY = {"ts": "js", "tsx": "js", "typescript": "js", "js": "js", "jsx": "js", "mjs": "js", "cjs": "js",
               "javascript": "js", "py": "py", "python": "py", "php": "php", "rb": "rb", "ruby": "rb", "swift": "swift"}
DECLARED_CLASS = re.compile(r"\b(?:class|struct)\s+([A-Za-z_$][\w$]*)")
NOTE_LIMIT = 240
TEXT_LIMIT = 320
ROLE_LIMIT = 40


def word_re(symbol: str) -> re.Pattern[str]:
    return re.compile(r"(?<![\w$])" + re.escape(symbol) + r"(?![\w$])")


def split_lines(text: str) -> list[str]:
    """Split on newlines only, so form feeds or U+2028 inside strings keep editor line numbers."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [line[:-1] if line.endswith("\r") else line for line in lines]


def common_indent(texts: list[str]) -> int:
    """Length of the whitespace prefix shared by all non-blank lines; the page hides it for display only."""
    prefixes = [t[: len(t) - len(t.lstrip(" \t"))] for t in texts if t.strip(" \t")]
    return len(os.path.commonprefix(prefixes)) if prefixes else 0


class Builder:
    def __init__(self, spec: dict, spec_dir: Path):
        self.spec = spec
        self.root = (spec_dir / spec.get("root", ".")).resolve()
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.files: dict[str, list[str] | None] = {}
        self.nodes: dict[str, dict] = {}
        self.groups: dict[str, dict] = {}
        self.parent: dict[str, str] = {}

    # ---- source access -------------------------------------------------
    def source(self, rel: str) -> list[str] | None:
        if rel not in self.files:
            try:
                with open(self.root / rel, encoding="utf-8", newline="") as handle:
                    self.files[rel] = split_lines(handle.read())
            except (OSError, UnicodeDecodeError) as exc:
                self.errors.append(f"cannot read {rel}: {exc}")
                self.files[rel] = None
        return self.files[rel]

    def file_line(self, rel: str, n: int, where: str) -> str | None:
        src = self.source(rel)
        if src is None:
            return None
        if not 1 <= n <= len(src):
            self.errors.append(f"{where}: line {n} is outside {rel} (1-{len(src)})")
            return None
        return src[n - 1]

    def href(self, rel: str | None, line: int | None) -> str | None:
        template = self.spec.get("link")
        if not template or not rel or line is None:
            return None
        return (
            template.replace("{path}", rel)
            .replace("{abs_path}", str(self.root / rel))
            .replace("{line}", str(line))
        )

    # ---- nodes and groups ----------------------------------------------
    def code_lines(self, raw: dict, where: str) -> list[dict]:
        if "code" in raw:
            start = raw.get("start_line", 1)
            numbered = list(enumerate(split_lines(str(raw["code"])), start))
        elif "file" in raw and "lines" in raw:
            src = self.source(raw["file"])
            if src is None:
                return []
            try:
                first, last = (int(v) for v in raw["lines"])
            except (TypeError, ValueError):
                self.errors.append(f"{where}: lines must be [first, last]")
                return []
            if not 1 <= first <= last <= len(src):
                self.errors.append(f"{where}: lines {first}-{last} are outside {raw['file']} (1-{len(src)})")
                return []
            numbered = [(n, src[n - 1]) for n in range(first, last + 1)]
        else:
            self.errors.append(f"{where}: needs either code, or file and lines")
            return []

        shown = {n for n, _ in numbered}
        omit = []
        for item in raw.get("omit", []):
            if not (isinstance(item, list) and len(item) == 2 and item[0] <= item[1]):
                self.errors.append(f"{where}: omit entries must be [first, last]")
                continue
            if not {item[0], item[1]} <= shown:
                self.errors.append(f"{where}: omit {item} is outside the block's lines")
                continue
            omit.append(item)

        out: list[dict] = []
        for n, text in numbered:
            hidden = next((r for r in omit if r[0] <= n <= r[1]), None)
            if hidden:
                if not out or out[-1].get("omit") != hidden:
                    out.append({"omit": hidden})
                continue
            out.append({"n": n, "t": text})
        if not any("n" in line for line in out):
            self.errors.append(f"{where}: every line is omitted")
        return out

    def claim(self, ident: object, where: str) -> str | None:
        if not isinstance(ident, str) or not ident:
            self.errors.append(f"{where}: missing id")
            return None
        if ident in self.nodes or ident in self.groups:
            self.errors.append(f"{where}: duplicate id {ident!r}")
            return None
        return ident

    def add_nodes(self) -> None:
        for i, raw in enumerate(self.spec.get("nodes", [])):
            where = f"nodes[{i}]"
            nid = self.claim(raw.get("id"), where)
            if nid is None:
                continue
            where = f"node {nid!r}"
            lines = self.code_lines(raw, where)
            numbers = [line["n"] for line in lines if "n" in line]
            role = raw.get("role", "")
            if len(role) > ROLE_LIMIT:
                self.warnings.append(f"{where}: role is {len(role)} characters; keep it a short label")
            self.nodes[nid] = {
                "id": nid,
                "name": raw.get("name", nid),
                "kind": raw.get("kind", ""),
                "role": role,
                "file": raw.get("file"),
                "lang": raw.get("lang", self.spec.get("lang", "")),
                "lines": lines,
                "indent": common_indent([line["t"] for line in lines if "t" in line]),
                "href": self.href(raw.get("file"), numbers[0] if numbers else None),
            }

    def add_groups(self) -> None:
        for i, raw in enumerate(self.spec.get("groups", [])):
            where = f"groups[{i}]"
            gid = self.claim(raw.get("id"), where)
            if gid is None:
                continue
            where = f"group {gid!r}"
            rel = raw.get("file")
            ends = {}
            for part in ("header", "footer"):
                n = raw.get(f"{part}_line")
                text = raw.get(part)
                if n is not None and rel:
                    text = self.file_line(rel, int(n), where)
                elif text is not None:
                    n = None
                if text is not None:
                    ends[part] = {"n": n, "t": str(text)}
            if "header" not in ends:
                self.errors.append(f"{where}: needs header, or file and header_line")
            layout = raw.get("layout")
            if not self.layout_shape_ok(layout, f"{where} layout"):
                layout = []
            self.groups[gid] = {
                "id": gid,
                "name": raw.get("name", gid),
                "kind": raw.get("kind", "class"),
                "file": rel,
                "lang": raw.get("lang", self.spec.get("lang", "")),
                "header": ends.get("header"),
                "footer": ends.get("footer"),
                "layout": layout,
                "href": self.href(rel, (ends.get("header") or {}).get("n")),
            }

    def layout_shape_ok(self, layout: object, where: str) -> bool:
        ok = (
            isinstance(layout, list)
            and layout
            and all(isinstance(col, list) and col and all(isinstance(i, str) for i in col) for col in layout)
        )
        if not ok:
            self.errors.append(f"{where}: must be a non-empty list of columns, each a non-empty list of ids")
        return bool(ok)

    def check_layout(self) -> dict[str, str]:
        """Place every node and group exactly once; return child -> parent group."""
        top = self.spec.get("layout")
        if not self.layout_shape_ok(top, "layout"):
            return {}
        seen: dict[str, int] = {}
        parent: dict[str, str] = {}

        def walk(layout: list, owner: str | None, trail: tuple[str, ...]) -> None:
            for col in layout:
                for ident in col:
                    if ident not in self.nodes and ident not in self.groups:
                        self.errors.append(f"layout: unknown id {ident!r}")
                        continue
                    seen[ident] = seen.get(ident, 0) + 1
                    if owner:
                        parent[ident] = owner
                    if ident in self.groups:
                        if ident in trail:
                            self.errors.append(f"layout: group {ident!r} contains itself")
                            continue
                        walk(self.groups[ident]["layout"], ident, trail + (ident,))

        walk(top, None, ())
        self.parent = parent
        for ident in [*self.nodes, *self.groups]:
            count = seen.get(ident, 0)
            if count == 0:
                self.errors.append(f"layout: {ident!r} is not placed")
            elif count > 1:
                self.errors.append(f"layout: {ident!r} is placed {count} times")
        return parent

    # ---- edges and steps -------------------------------------------------
    def shown_lines(self, ident: str) -> list[dict]:
        if ident in self.nodes:
            return [line for line in self.nodes[ident]["lines"] if "n" in line or "t" in line]
        group = self.groups[ident]
        return [part for part in (group["header"], group["footer"]) if part]

    def line_numbers(self, ident: str) -> set[int]:
        return {line["n"] for line in self.shown_lines(ident) if line.get("n") is not None}

    def name_of(self, ident: str) -> str:
        return (self.nodes.get(ident) or self.groups[ident])["name"]

    def pick_line(self, ident: str, n: int | None, matches, what: str, where: str, unique: bool) -> dict | None:
        """Find the shown line of ident that matches; an explicit n selects among repeats."""
        shown = self.shown_lines(ident)
        if n is not None:
            line = next((ln for ln in shown if ln.get("n") == n), None)
            if line is None:
                self.errors.append(f"{where}: line {n} is not shown in {ident!r}")
            elif not matches(line["t"]):
                self.errors.append(f"{where}: {what} is not on line {n} of {ident!r}")
                return None
            return line
        hits = [ln for ln in shown if matches(ln["t"])]
        if not hits:
            self.errors.append(f"{where}: {what} is not on any shown line of {ident!r}")
            return None
        if unique and len(hits) > 1:
            lines = ", ".join(str(ln.get("n")) for ln in hits)
            self.errors.append(f"{where}: {what} matches lines {lines} of {ident!r}; set from_line to choose one")
            return None
        return hits[0]

    def binding(self, raw: dict, dst: str, symbol: str, target_symbol: str, where: str) -> dict | None:
        """Evidence that the name used at the call site refers to the target's differently named definition."""
        given = raw.get("binding")
        if given:
            rel, n, text = given.get("file"), given.get("line"), given.get("text", "")
            line = self.file_line(rel, n, where) if rel and isinstance(n, int) else None
            if line is None or not text or text not in line:
                self.errors.append(f"{where}: binding text {text!r} is not on {rel}:{n}")
                return None
            if not (word_re(symbol).search(text) and word_re(target_symbol).search(text)):
                self.errors.append(f"{where}: binding {text!r} must name both {symbol!r} and {target_symbol!r}")
                return None
            return {"file": rel, "line": n, "text": text}
        owner = self.groups.get(self.parent.get(dst, ""))
        header = owner and owner["header"]
        declared = header and DECLARED_CLASS.search(header["t"])
        lang = LANG_FAMILY.get(str(self.nodes.get(dst, {}).get("lang", "")).lower())
        names, syntax = CONSTRUCTORS.get(lang, (set(), ""))
        evidence = raw.get("evidence", "")
        if (declared and declared.group(1) == symbol and target_symbol in names
                and re.search(syntax.replace("{cls}", re.escape(symbol)), evidence)):
            return {"file": owner["file"], "line": header["n"], "text": header["t"].strip()}
        self.errors.append(
            f"{where}: symbol {symbol!r} and target_symbol {target_symbol!r} differ; add binding "
            f"(file, line, text naming both). Automatic binding covers only a construction call of the declared "
            f"class to its constructor in JavaScript/TypeScript, Python, PHP, Ruby, or Swift."
        )
        return None

    def build_edges(self) -> list[dict]:
        edges = []
        used: set[str] = set()
        for i, raw in enumerate(self.spec.get("edges", [])):
            eid = raw.get("id") or f"e{i + 1}"
            where = f"edge {eid!r}"
            if eid in used:
                self.errors.append(f"{where}: duplicate edge id")
                continue
            used.add(eid)
            src, dst, kind = raw.get("from"), raw.get("to"), raw.get("kind")
            evidence = raw.get("evidence", "")
            known = [*self.nodes, *self.groups]
            if src not in known or dst not in known:
                self.errors.append(f"{where}: from and to must be node or group ids (got {src!r} -> {dst!r})")
                continue
            if kind not in EDGE_KINDS:
                self.errors.append(f"{where}: kind must be one of {', '.join(EDGE_KINDS)} (got {kind!r})")
                continue
            if not evidence:
                self.errors.append(f"{where}: evidence is required")
                continue
            from_line = self.pick_line(src, raw.get("from_line"), lambda t: evidence in t, f"evidence {evidence!r}", where, unique=True)
            if from_line is None:
                continue
            symbol = raw.get("symbol") or self.name_of(dst)
            if not word_re(symbol).search(evidence):
                self.errors.append(f"{where}: symbol {symbol!r} does not appear in the evidence {evidence!r}")
                continue
            target_symbol = raw.get("target_symbol") or symbol
            pattern = word_re(target_symbol)
            to_line = self.pick_line(dst, raw.get("to_line"), pattern.search, f"symbol {target_symbol!r}", where, unique=False)
            if to_line is None:
                continue
            binding = None
            if target_symbol != symbol:
                binding = self.binding(raw, dst, symbol, target_symbol, where)
                if binding is None:
                    continue
            edges.append({
                "id": eid,
                "from": src,
                "to": dst,
                "kind": kind,
                "label": raw.get("label", ""),
                "evidence": evidence,
                "symbol": symbol,
                "target_symbol": target_symbol,
                "binding": binding,
                "inferred": bool(raw.get("inferred", False)),
                "from_line": from_line.get("n"),
                "to_line": to_line.get("n"),
            })
        return edges

    def build_steps(self, edges: list[dict]) -> list[dict]:
        by_id = {e["id"]: e for e in edges}
        known = {*self.nodes, *self.groups}
        steps = []
        for i, raw in enumerate(self.spec.get("steps", [])):
            where = f"steps[{i}]"
            title = raw.get("title", "")
            if not title:
                self.errors.append(f"{where}: title is required")
            text = raw.get("text", "")
            if len(text) > TEXT_LIMIT:
                self.warnings.append(f"{where}: text is {len(text)} characters; move detail into notes beside the code")
            focus: list[str] = []
            highlight: dict[str, set[int]] = {}

            def touch(ident: str, line: int | None = None) -> None:
                if ident not in focus:
                    focus.append(ident)
                if line is not None:
                    highlight.setdefault(ident, set()).add(line)

            for ident in raw.get("focus", []):
                if ident not in known:
                    self.errors.append(f"{where}: unknown focus id {ident!r}")
                else:
                    touch(ident)
            step_edges = []
            for eid in raw.get("edges", []):
                edge = by_id.get(eid)
                if edge is None:
                    self.errors.append(f"{where}: unknown edge {eid!r}")
                    continue
                step_edges.append(eid)
                touch(edge["from"], edge["from_line"])
                touch(edge["to"], edge["to_line"])
            for ident, numbers in raw.get("lines", {}).items():
                if ident not in known:
                    self.errors.append(f"{where}: lines refer to unknown id {ident!r}")
                    continue
                for n in numbers:
                    if n not in self.line_numbers(ident):
                        self.errors.append(f"{where}: line {n} is not shown in {ident!r}")
                    else:
                        touch(ident, n)
            notes = []
            for j, note in enumerate(raw.get("notes", [])):
                nwhere = f"{where}.notes[{j}]"
                ident, line, ntext = note.get("node"), note.get("line"), note.get("text", "")
                if ident not in known:
                    self.errors.append(f"{nwhere}: unknown node {ident!r}")
                    continue
                if line is not None and line not in self.line_numbers(ident):
                    self.errors.append(f"{nwhere}: line {line} is not shown in {ident!r}")
                    continue
                if not ntext:
                    self.errors.append(f"{nwhere}: text is required")
                    continue
                if len(ntext) > NOTE_LIMIT:
                    self.warnings.append(f"{nwhere}: note is {len(ntext)} characters; split it or shorten it")
                side = note.get("side")
                if side is not None and side not in NOTE_SIDES:
                    self.errors.append(f"{nwhere}: side must be one of {', '.join(NOTE_SIDES)}")
                    side = None
                touch(ident, line)
                notes.append({"node": ident, "line": line, "text": ntext, "side": side})
            if not focus:
                self.errors.append(f"{where}: nothing to show; add edges, notes, lines, or focus")
            steps.append({
                "title": title,
                "text": text,
                "focus": focus,
                "edges": step_edges,
                "highlight": {k: sorted(v) for k, v in highlight.items()},
                "notes": notes,
            })
        return steps

    def build(self) -> dict:
        for key in ("title", "question"):
            if not self.spec.get(key):
                self.errors.append(f"{key} is required")
        self.add_nodes()
        self.add_groups()
        parent = self.check_layout()
        edges = self.build_edges()
        steps = self.build_steps(edges)
        if not steps:
            self.warnings.append("no steps: the page will show only the overview")
        focused = {i for s in steps for i in s["focus"]}
        for nid in self.nodes:
            if nid not in focused:
                self.warnings.append(f"node {nid!r} is never focused by a step")
        walked = {e for s in steps for e in s["edges"]}
        for edge in edges:
            if edge["id"] not in walked:
                self.warnings.append(f"edge {edge['id']!r} is never walked by a step")
        return {
            "title": self.spec.get("title", ""),
            "question": self.spec.get("question", ""),
            "answer": self.spec.get("answer", ""),
            "source_note": self.spec.get("source_note", ""),
            "nodes": list(self.nodes.values()),
            "groups": list(self.groups.values()),
            "parent": parent,
            "layout": self.spec.get("layout", []),
            "edges": edges,
            "steps": steps,
        }


def render_html(data: dict) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\u0021--")
    if template.count(DATA_SLOT) != 1:
        raise RuntimeError(f"{TEMPLATE} must contain {DATA_SLOT} exactly once")
    return template.replace(TITLE_SLOT, html.escape(data["title"])).replace(DATA_SLOT, payload)


def find_chrome() -> str | None:
    """Prefer chrome-headless-shell: full Chrome can hang in headless mode while another instance runs."""
    home = Path.home()
    cached = sorted(
        [
            *home.glob("Library/Caches/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell"),
            *home.glob(".cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell"),
            *home.glob(".cache/puppeteer/chrome-headless-shell/*/*/chrome-headless-shell"),
        ],
        reverse=True,
    )
    candidates = [
        os.environ.get("CHROME"),
        shutil.which("chrome-headless-shell"),
        *map(str, cached),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        *(shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome")),
    ]
    return next((c for c in candidates if c and Path(c).exists()), None)


CHECK_SIZES = ("1440x900", "669x900", "390x844")


def page_report(page: Path, size: str, chrome: str) -> dict | str:
    """Open the page headless with ?check at one window size; return its self-check report or an error."""
    width, height = size.split("x")
    headless = [] if "headless-shell" in Path(chrome).name else ["--headless=new", "--use-mock-keychain"]
    with tempfile.TemporaryDirectory() as profile:
        cmd = [
            chrome, *headless, "--disable-gpu", "--hide-scrollbars", "--no-first-run",
            f"--user-data-dir={profile}", f"--window-size={width},{height}", "--virtual-time-budget=5000",
            "--dump-dom", page.resolve().as_uri() + "?check",
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return f"{chrome}: {exc}"
    match = re.search(r'<pre id="storyline-check"[^>]*>(.*?)</pre>', result.stdout, re.S)
    if not match:
        return f"the page did not report a result ({result.stderr[-500:].strip()})"
    return json.loads(html.unescape(match.group(1)))


def render_check(page: Path, sizes: tuple[str, ...] = CHECK_SIZES) -> int:
    """Run the page's self-check at each size; print issues. Exit code as documented above."""
    chrome = find_chrome()
    if chrome is None:
        print("render check not run: no Chrome or Chromium found (set CHROME=/path/to/browser)", file=sys.stderr)
        return 3
    total = 0
    for size in sizes:
        report = page_report(page, size, chrome)
        if isinstance(report, str):
            print(f"render check not run at {size}: {report}", file=sys.stderr)
            return 3
        modes = [v["mode"] for v in report["views"][1:]]
        for issue in report["issues"]:
            print(f"render {size}: {issue}")
        for view in report["views"]:
            if size == sizes[0] and view["mode"] == "stack":
                print(f"render {size}: note: step {view['step']} is listed, not shown on the map; focus fewer or closer blocks")
            if view.get("outside"):
                print(f"render {size}: note: step {view['step']} frames {', '.join(view['framed'])}; "
                      f"{', '.join(view['outside'])} stays outside the frame")
        print(
            f"render check {size}: viewport {report['viewport'][0]}x{report['viewport'][1]}, "
            f"{report['edges_drawn']} edges drawn, steps on map {modes.count('map')}, "
            f"steps as stacked list {modes.count('stack')}, {len(report['issues'])} issue(s)"
        )
        total += len(report["issues"])
    return 1 if total else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("spec", type=Path)
    parser.add_argument("-o", "--out", type=Path, help="output HTML (default: SPEC with .html suffix)")
    parser.add_argument("--check", action="store_true", help="validate only; write nothing")
    parser.add_argument("--render-check", action="store_true", help="after building, run the page's self-check in headless Chrome")
    args = parser.parse_args(argv)

    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot load {args.spec}: {exc}", file=sys.stderr)
        return 2
    builder = Builder(spec, args.spec.resolve().parent)
    data = builder.build()
    for warning in builder.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    for error in builder.errors:
        print(f"error: {error}", file=sys.stderr)
    if builder.errors:
        return 1
    summary = f"{len(data['nodes'])} nodes, {len(data['groups'])} groups, {len(data['edges'])} edges, {len(data['steps'])} steps"
    if args.check:
        print(f"valid: {summary}")
        return 0
    out = args.out or args.spec.with_suffix(".html")
    try:
        out.write_text(render_html(data), encoding="utf-8")
    except (OSError, RuntimeError) as exc:
        print(f"error: cannot write {out}: {exc}", file=sys.stderr)
        return 2
    print(f"built {out} ({summary})")
    return render_check(out) if args.render_check else 0


if __name__ == "__main__":
    sys.exit(main())

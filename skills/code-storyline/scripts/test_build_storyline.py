"""Focused builder checks: source fidelity, edge evidence, layout, and exit codes. No browser needed."""

import contextlib
import copy
import html
import importlib.util
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("build_storyline", Path(__file__).with_name("build_storyline.py"))
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)

SOURCE = """class Store {
  constructor(private items: Map<string, Item>) {}

  get(id: string): Item {
    const item = this.items.get(id);
    if (!item) throw new Error(`missing ${id}`);
    return item;
  }
}

interface Item { id: string; price: number; }

function total(ids: string[], store: Store): number {
  // a comment with </script> inside
  let sum = 0;
  for (const id of ids) sum += store.get(id).price;
  return sum;
}
"""

SPEC = {
    "title": "How total sums prices",
    "question": "What does `total` add up?",
    "lang": "ts",
    "nodes": [
        {"id": "total", "kind": "function", "file": "store.ts", "lines": [13, 18], "omit": [[15, 15]]},
        {"id": "get", "kind": "method", "file": "store.ts", "lines": [4, 8]},
        {"id": "ctor", "name": "constructor", "kind": "constructor", "file": "store.ts", "lines": [2, 2]},
        {"id": "Item", "kind": "interface", "file": "store.ts", "lines": [11, 11]},
    ],
    "groups": [{"id": "Store", "file": "store.ts", "header_line": 1, "footer_line": 9, "layout": [["get"], ["ctor"]]}],
    "layout": [["total"], ["Store"], ["Item"]],
    "edges": [
        {"id": "e1", "from": "total", "to": "get", "kind": "call", "evidence": "store.get(id)"},
        {"id": "e2", "from": "get", "to": "ctor", "kind": "data", "evidence": "this.items.get(id)", "symbol": "items"},
        {"id": "e3", "from": "ctor", "to": "Item", "kind": "type", "evidence": "Map<string, Item>"},
    ],
    "steps": [
        {"title": "Call `get`", "edges": ["e1"], "notes": [{"node": "total", "line": 16, "text": "Adds each price."}]},
        {"title": "Data behind `get`", "edges": ["e2", "e3"]},
    ],
}


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "store.ts").write_text(SOURCE, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, mutate=None):
        spec_data = copy.deepcopy(SPEC)
        if mutate:
            mutate(spec_data)
        builder = bs.Builder(spec_data, self.dir)
        return builder.build(), builder

    def write_spec(self, mutate=None):
        spec_data = copy.deepcopy(SPEC)
        if mutate:
            mutate(spec_data)
        path = self.dir / "storyline.json"
        path.write_text(json.dumps(spec_data), encoding="utf-8")
        return path

    def test_copies_source_lines_and_anchors_edges_to_them(self):
        data, builder = self.build()
        self.assertEqual(builder.errors, [])
        nodes = {n["id"]: n for n in data["nodes"]}
        self.assertEqual(nodes["get"]["lines"][0], {"n": 4, "t": "  get(id: string): Item {"})
        self.assertEqual(nodes["get"]["indent"], 2)
        self.assertIn({"omit": [15, 15]}, nodes["total"]["lines"])
        self.assertEqual(data["groups"][0]["header"], {"n": 1, "t": "class Store {"})
        anchors = {e["id"]: (e["from_line"], e["to_line"]) for e in data["edges"]}
        self.assertEqual(anchors, {"e1": (16, 4), "e2": (5, 2), "e3": (2, 11)})
        self.assertEqual(data["steps"][0]["focus"], ["total", "get"])
        self.assertEqual(data["steps"][0]["highlight"], {"total": [16], "get": [4]})
        self.assertEqual(data["parent"], {"get": "Store", "ctor": "Store"})

    def test_embedded_source_cannot_close_the_data_script(self):
        data, _ = self.build()
        page = bs.render_html(data)
        block = re.search(r'<script id="storyline-data" type="application/json">(.*?)</script>', page, re.S).group(1)
        lines = [l["t"] for n in json.loads(block)["nodes"] for l in n["lines"] if "t" in l]
        self.assertIn("  // a comment with </script> inside", lines)

    def test_rejects_edge_the_source_code_does_not_show(self):
        # Like drawing Inventory -> Order in the reel: the class shell never names the type.
        data, builder = self.build(lambda s: s["edges"].append(
            {"id": "bad", "from": "Store", "to": "Item", "kind": "type", "evidence": "Item"}))
        self.assertTrue(any("'bad'" in e and "not on any shown line of 'Store'" in e for e in builder.errors), builder.errors)

    def test_rejects_symbol_missing_from_evidence_or_target(self):
        cases = {
            "not in evidence": ({"from": "total", "to": "Item", "kind": "type", "evidence": "store: Store"}, "does not appear in the evidence"),
            "not in target": ({"from": "total", "to": "Item", "kind": "call", "evidence": "store.get(id)", "symbol": "get"}, "is not on any shown line of 'Item'"),
        }
        for name, (edge, message) in cases.items():
            with self.subTest(name):
                _, builder = self.build(lambda s: s["edges"].append({"id": "bad", **edge}))
                self.assertTrue(any(message in e for e in builder.errors), builder.errors)

    def test_rejects_evidence_and_notes_on_omitted_lines(self):
        def mutate(s):
            s["edges"].append({"id": "bad", "from": "total", "to": "get", "kind": "call", "evidence": "let sum = 0", "symbol": "sum"})
            s["steps"][0]["notes"].append({"node": "total", "line": 15, "text": "hidden"})
        _, builder = self.build(mutate)
        self.assertTrue(any("'bad'" in e and "not on any shown line" in e for e in builder.errors), builder.errors)
        self.assertTrue(any("line 15 is not shown in 'total'" in e for e in builder.errors), builder.errors)

    def test_layout_places_each_block_exactly_once(self):
        _, builder = self.build(lambda s: s.update(layout=[["total", "total"], ["Store"]]))
        self.assertIn("layout: 'total' is placed 2 times", builder.errors)
        self.assertIn("layout: 'Item' is not placed", builder.errors)

    def test_cli_exit_codes(self):
        valid = self.write_spec()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(bs.main([str(valid), "--check"]), 0)
            self.assertEqual(bs.main([str(valid), "-o", str(self.dir / "page.html")]), 0)
            invalid = self.write_spec(lambda s: s["edges"][0].update(evidence="store.fetch(id)"))
            self.assertEqual(bs.main([str(invalid), "--check"]), 1)
            self.assertEqual(bs.main([str(self.dir / "missing.json"), "--check"]), 2)
        self.assertTrue((self.dir / "page.html").read_text(encoding="utf-8").startswith("<!doctype html>"))

    def test_render_check_reports_not_run_without_a_browser(self):
        page = self.dir / "page.html"
        page.write_text("<!doctype html>", encoding="utf-8")
        with patch.object(bs, "find_chrome", return_value=None), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(bs.render_check(page), 3)
        self.assertIn("render check not run", err.getvalue())



# A second language: literal tabs and a trailing space inside strings, an aliased import,
# a constructor call, a nested call, and the same call before and after a mutation.
TEXT_PY = "\n".join([
    '"""Message text helpers."""',
    "",
    'SIGNATURE = """',
    "-- ",  # the e-mail signature delimiter: two dashes and a trailing space
    "The Example Team",
    '"""',
    "",
    "",
    "def format_greeting(name):",
    "    if not name.strip():",
    '        raise ValueError("name is empty")',
    '    return f"Hello {name}, welcome aboard." + SIGNATURE',
]) + "\n"

WELCOME_PY = "\n".join([
    '"""Send a welcome message to a new user."""',
    "from text import format_greeting as greeting",
    "",
    "",
    "class Outbox:",
    "    def __init__(self, channel):",
    "        self.channel = channel",
    "        self.sent = []",
    "",
    "    def check(self):",
    "        if len(self.sent) >= 3:",
    '            raise RuntimeError("outbox full")',
    "",
    "    def send(self, text):",
    "        self.check()",
    "        self.sent.append(text)",
    "        self.check()",
    "        return len(self.sent)",
    "",
    "",
    "def welcome(user, outbox=None):",
    '    outbox = outbox or Outbox("email")',
    '    count = outbox.send(greeting(user["name"]))',
    "    return f\"{user['name']}\t{outbox.channel}\t#{count}\"",  # literal tabs in the string
]) + "\n"

PY_SPEC = {
    "title": "How welcome sends a message",
    "question": "What does `welcome` return, and when does it raise?",
    "lang": "py",
    "nodes": [
        {"id": "welcome", "kind": "function", "file": "welcome.py", "lines": [21, 24]},
        {"id": "Outbox.__init__", "name": "__init__", "kind": "method", "file": "welcome.py", "lines": [6, 8]},
        {"id": "Outbox.send", "name": "send", "kind": "method", "file": "welcome.py", "lines": [14, 18]},
        {"id": "Outbox.check", "name": "check", "kind": "method", "file": "welcome.py", "lines": [10, 12]},
        {"id": "format_greeting", "kind": "function", "file": "text.py", "lines": [9, 12]},
        {"id": "SIGNATURE", "kind": "constant", "file": "text.py", "lines": [3, 6]},
    ],
    "groups": [{"id": "Outbox", "file": "welcome.py", "header_line": 5,
                "layout": [["Outbox.__init__", "Outbox.send"], ["Outbox.check"]]}],
    "layout": [["welcome"], ["format_greeting", "Outbox"], ["SIGNATURE"]],
    "edges": [
        {"id": "create", "from": "welcome", "to": "Outbox.__init__", "kind": "call", "evidence": 'Outbox("email")',
         "symbol": "Outbox", "target_symbol": "__init__", "label": "only without an outbox"},
        {"id": "greet", "from": "welcome", "to": "format_greeting", "kind": "call", "evidence": 'greeting(user["name"])',
         "symbol": "greeting", "target_symbol": "format_greeting", "label": "call 1: the argument runs first",
         "binding": {"file": "welcome.py", "line": 2, "text": "format_greeting as greeting"}},
        {"id": "send", "from": "welcome", "to": "Outbox.send", "kind": "call", "evidence": "outbox.send(", "symbol": "send", "label": "call 2"},
        {"id": "check_before", "from": "Outbox.send", "to": "Outbox.check", "kind": "call", "evidence": "self.check()", "from_line": 15, "label": "before append"},
        {"id": "check_after", "from": "Outbox.send", "to": "Outbox.check", "kind": "call", "evidence": "self.check()", "from_line": 17, "label": "after append"},
        {"id": "sig", "from": "format_greeting", "to": "SIGNATURE", "kind": "data", "evidence": "+ SIGNATURE"},
        {"id": "log", "from": "welcome", "to": "Outbox.__init__", "kind": "data", "evidence": "\t{outbox.channel}\t", "symbol": "channel"},
    ],
    "steps": [
        {"title": "Start at `welcome`", "focus": ["welcome"], "notes": [{"node": "welcome", "line": 24, "text": "Returns a tab-separated log line."}]},
        {"title": "Create an outbox", "edges": ["create"]},
        {"title": "Call 1: `greeting`", "edges": ["greet", "sig"]},
        {"title": "Call 2: `send`", "edges": ["send"]},
        {"title": "Check before and after the append", "edges": ["check_before", "check_after"]},
        {"title": "The log line reads `channel`", "edges": ["log"]},
    ],
}


class PythonFixtureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "text.py").write_text(TEXT_PY, encoding="utf-8")
        (self.dir / "welcome.py").write_text(WELCOME_PY, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, mutate=None):
        spec_data = copy.deepcopy(PY_SPEC)
        if mutate:
            mutate(spec_data)
        builder = bs.Builder(spec_data, self.dir)
        data = builder.build()
        return data, builder, {e["id"]: e for e in data["edges"]}

    def test_keeps_tabs_and_trailing_spaces_exactly(self):
        data, builder, edges = self.build()
        self.assertEqual(builder.errors, [])
        nodes = {n["id"]: n for n in data["nodes"]}
        self.assertEqual([l["t"] for l in nodes["SIGNATURE"]["lines"]], ['SIGNATURE = """', "-- ", "The Example Team", '"""'])
        self.assertEqual(nodes["welcome"]["lines"][3]["t"], WELCOME_PY.split("\n")[23])
        self.assertIn("\t{outbox.channel}\t", nodes["welcome"]["lines"][3]["t"])
        self.assertEqual(edges["log"]["from_line"], 24)
        # Indentation is hidden for display only; the text keeps it.
        self.assertEqual(nodes["Outbox.send"]["indent"], 4)
        self.assertEqual(nodes["Outbox.send"]["lines"][0]["t"], "    def send(self, text):")

    def test_alias_and_constructor_calls_bind_to_differently_named_targets(self):
        data, builder, edges = self.build()
        self.assertEqual(builder.errors, [])
        self.assertEqual(edges["greet"]["binding"], {"file": "welcome.py", "line": 2, "text": "format_greeting as greeting"})
        self.assertEqual((edges["greet"]["from_line"], edges["greet"]["to_line"]), (23, 9))
        self.assertEqual(edges["create"]["binding"]["text"], "class Outbox:")
        self.assertEqual((edges["create"]["from_line"], edges["create"]["to_line"]), (22, 6))

    def test_rejects_name_changes_without_binding_evidence(self):
        cases = {
            "alias without binding": (lambda s: s["edges"][1].pop("binding"), "differ; add binding"),
            "class call bound to a method": (lambda s: s["edges"].append(
                {"id": "bad", "from": "welcome", "to": "Outbox.send", "kind": "call", "evidence": 'Outbox("email")',
                 "symbol": "Outbox", "target_symbol": "send"}), "differ; add binding"),
            "binding names one side": (lambda s: s["edges"][1]["binding"].update(text="from text import"), "must name both"),
        }
        for name, (mutate, message) in cases.items():
            with self.subTest(name):
                _, builder, _ = self.build(mutate)
                self.assertTrue(any(message in e for e in builder.errors), builder.errors)

    def test_repeated_call_needs_from_line(self):
        data, builder, edges = self.build()
        self.assertEqual((edges["check_before"]["from_line"], edges["check_after"]["from_line"]), (15, 17))
        self.assertEqual(data["steps"][4]["highlight"]["Outbox.send"], [15, 17])
        cases = {
            "no selector": (lambda s: s["edges"][3].pop("from_line"), "matches lines 15, 17 of 'Outbox.send'; set from_line"),
            "wrong selector": (lambda s: s["edges"][3].update(from_line=16), "is not on line 16 of 'Outbox.send'"),
        }
        for name, (mutate, message) in cases.items():
            with self.subTest(name):
                _, builder, _ = self.build(mutate)
                self.assertTrue(any(message in e for e in builder.errors), builder.errors)


SHAPES_TS = """class Base {
  constructor(public id: string) {}
}

class Child extends Base {
  constructor() {
    super("child");
  }
}

function make() {
  const a = new Base("a");
  const b = new Child();
  return [a, b];
}
"""

JOB_PY = """class Job:
    def initialize(self):
        self.ready = True


def run():
    job = Job()
    job.initialize()
"""


class ConstructorBindingTests(unittest.TestCase):
    """Automatic binding needs a construction of the declared class and that language's constructor name."""

    def build(self, files, spec_data):
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in files.items():
                (Path(tmp) / name).write_text(text, encoding="utf-8")
            builder = bs.Builder(spec_data, Path(tmp))
            data = builder.build()
        return builder.errors, {e["id"]: e for e in data["edges"]}

    def test_typescript_binds_only_the_constructed_class(self):
        spec_data = {
            "title": "t", "question": "q", "lang": "ts",
            "nodes": [
                {"id": "make", "file": "shapes.ts", "lines": [11, 15]},
                {"id": "Base.ctor", "name": "constructor", "file": "shapes.ts", "lines": [2, 2]},
                {"id": "Child.ctor", "name": "constructor", "file": "shapes.ts", "lines": [6, 8]},
            ],
            "groups": [
                {"id": "Base", "file": "shapes.ts", "header_line": 1, "footer_line": 3, "layout": [["Base.ctor"]]},
                {"id": "Child", "file": "shapes.ts", "header_line": 5, "footer_line": 9, "layout": [["Child.ctor"]]},
            ],
            "layout": [["make"], ["Base", "Child"]],
            "edges": [
                {"id": "child", "from": "make", "to": "Child.ctor", "kind": "call", "evidence": "new Child()",
                 "symbol": "Child", "target_symbol": "constructor"},
                {"id": "wrong", "from": "make", "to": "Child.ctor", "kind": "call", "evidence": 'new Base("a")',
                 "symbol": "Base", "target_symbol": "constructor"},
            ],
            "steps": [{"title": "s", "edges": ["child"]}],
        }
        errors, edges = self.build({"shapes.ts": SHAPES_TS}, spec_data)
        self.assertEqual(edges["child"]["binding"]["text"], "class Child extends Base {")
        self.assertNotIn("wrong", edges)
        self.assertTrue(any("'wrong'" in e and "differ; add binding" in e for e in errors), errors)

    def test_python_initialize_and_static_calls_are_not_constructors(self):
        def spec_with(edge):
            return {
                "title": "t", "question": "q", "lang": "py",
                "nodes": [{"id": "run", "file": "job.py", "lines": [6, 8]},
                          {"id": "Job.initialize", "name": "initialize", "file": "job.py", "lines": [2, 3]}],
                "groups": [{"id": "Job", "file": "job.py", "header_line": 1, "layout": [["Job.initialize"]]}],
                "layout": [["run"], ["Job"]],
                "edges": [{"id": "bad", "from": "run", "to": "Job.initialize", "kind": "call", **edge}],
                "steps": [{"title": "s", "focus": ["run"]}],
            }
        cases = {
            "initialize is not a Python constructor": {"evidence": "Job()", "symbol": "Job", "target_symbol": "initialize"},
            "a method call on an instance is not a construction": {"evidence": "job.initialize()", "symbol": "job", "target_symbol": "initialize"},
        }
        for name, edge in cases.items():
            with self.subTest(name):
                errors, edges = self.build({"job.py": JOB_PY}, spec_with(edge))
                self.assertNotIn("bad", edges)
                self.assertTrue(any("differ; add binding" in e for e in errors), errors)


# Zoom in and pan until the highlighted line starts inside the view but ends past it.
CLIP = """
  const key = (k, shiftKey = false) => document.dispatchEvent(new KeyboardEvent("keydown", { key: k, shiftKey }));
  const view = document.getElementById("viewport").getBoundingClientRect();
  const text = document.querySelector(LINE);
  for (let i = 0; i < 4; i++) key("+");
  for (let i = 0; i < 60 && text.getBoundingClientRect().left < view.left + 10; i++) key("ArrowLeft", true);
  out.start_visible = text.getBoundingClientRect().left >= view.left;
  out.end_clipped = text.getBoundingClientRect().right > view.right;
  out.after = storyline.issues();
"""

CLIP_ON_MAP = """
  storyline.show(1, false);
  out.before = storyline.issues();
  const LINE = "#canvas .ln.hl .tx";
""" + CLIP

LIST_THEN_MAP = """
  storyline.show(2, false);
  out.listed = !document.getElementById("stack").hidden;
  document.getElementById("stack-map").click();
  out.list_hidden = document.getElementById("stack").hidden;
  const LINE = '#canvas .ln.hl[data-owner="welcome"] .tx';
""" + CLIP


@unittest.skipUnless(bs.find_chrome(), "no Chrome or Chromium for the render checks")
class RenderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "text.py").write_text(TEXT_PY, encoding="utf-8")
        (self.dir / "welcome.py").write_text(WELCOME_PY, encoding="utf-8")
        builder = bs.Builder(copy.deepcopy(PY_SPEC), self.dir)
        self.page = self.dir / "page.html"
        self.page.write_text(bs.render_html(builder.build()), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_narrow_window_lists_steps_that_do_not_fit_instead_of_clipping(self):
        report = bs.page_report(self.page, "390x844", bs.find_chrome())
        self.assertIsInstance(report, dict, report)
        self.assertEqual(report["issues"], [])
        self.assertIn("stack", [v["mode"] for v in report["views"]])

    def probe(self, body, size):
        """Run a script against the built page in headless Chrome and return what it recorded in `out`."""
        script = ("<script>(function run() {\n"
                  "  if (!window.storyline || !document.getElementById('dots').children.length) return setTimeout(run, 20);\n"
                  "  const out = {};" + body +
                  "  const pre = document.createElement('pre'); pre.id = 'probe'; pre.textContent = JSON.stringify(out);"
                  " document.body.appendChild(pre);\n})();</script>")
        page = self.dir / "probe.html"
        page.write_text(self.page.read_text(encoding="utf-8").replace("</body>", script + "</body>"), encoding="utf-8")
        chrome = bs.find_chrome()
        headless = [] if "headless-shell" in Path(chrome).name else ["--headless=new", "--use-mock-keychain"]
        result = subprocess.run([chrome, *headless, "--disable-gpu", f"--user-data-dir={self.dir / 'profile'}",
                                 f"--window-size={size}", "--virtual-time-budget=4000", "--dump-dom", page.as_uri()],
                                capture_output=True, text=True, timeout=60)
        return json.loads(html.unescape(re.search(r'<pre id="probe">(.*?)</pre>', result.stdout, re.S).group(1)))

    def test_check_reports_a_highlighted_line_clipped_past_its_first_characters(self):
        out = self.probe(CLIP_ON_MAP, "900,900")
        self.assertEqual(out["before"], [])
        self.assertTrue(out["start_visible"] and out["end_clipped"], out)
        self.assertTrue(any("highlighted line 24 of welcome is clipped" in i for i in out["after"]), out["after"])

    def test_check_inspects_the_map_after_show_on_map(self):
        out = self.probe(LIST_THEN_MAP, "390,844")
        self.assertTrue(out["listed"] and out["list_hidden"], out)
        self.assertTrue(out["start_visible"] and out["end_clipped"], out)
        self.assertTrue(any("highlighted line 22 of welcome is clipped" in i for i in out["after"]), out["after"])


if __name__ == "__main__":
    unittest.main()

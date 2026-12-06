#!/usr/bin/env python3
"""Focused unit tests for design_slop_scan.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design_slop_scan as scanner  # noqa: E402


STACKED_AI_LANDING = """
import { ArrowRight, ArrowUpRight, Sparkles } from "lucide-react";
import { motion } from "motion/react";
import { Instrument_Serif } from "next/font/google";

const serif = Instrument_Serif({ weight: "400" });

export default function LandingPage() {
  return (
    <main className="bg-[#F4F1EA] text-zinc-900">
      <div className="pointer-events-none absolute blur-3xl bg-gradient-to-r from-purple-600 to-blue-600" />
      <section className="hero">
        <span className="rounded-full border px-3 py-1 font-mono text-xs">
          <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
          v2.4 parallel sub-agents are here →
        </span>
        <h1 className="tracking-tighter leading-none">
          Ship from the <em className="italic">shell.</em>
        </h1>
        <p className="text-sm uppercase">SPECIALTY COFFEE, EVERYDAY MAGIC</p>
        <p>Built for people who do the real work.</p>
        <button className="btn">Deploy your first agent <ArrowUpRight /></button>
        <button className="btn">Start for free <Sparkles /></button>
        <a className="btn px-4 py-2 border rounded">Explore the SDK <ArrowRight /></a>
        <p className="font-mono">macOS · Linux · Windows · MIT licensed</p>
      </section>

      <motion.section whileInView={{ opacity: 1, y: 0 }}>
        <span className="text-xs uppercase tracking-widest font-mono">// data products</span>
        <h2>One gateway. Every agent.</h2>
        <div className="grid grid-cols-3 gap-6">
          <div className="rounded-xl border p-6">
            <div className="h-10 w-10 rounded-xl bg-zinc-100" />
            <span>01</span>
            <h3>Four quiet rules.</h3>
          </div>
          <div className="rounded-xl border p-6">
            <div className="h-10 w-10 rounded-xl bg-zinc-100" />
            <span>02</span>
            <h3>Fast setup.</h3>
          </div>
          <div className="rounded-xl border p-6">
            <div className="h-10 w-10 rounded-xl bg-zinc-100" />
            <span>03</span>
            <h3>Zero config.</h3>
          </div>
        </div>
      </motion.section>

      <motion.section whileInView={{ opacity: 1, y: 0 }}>
        <span className="text-[11px] uppercase tracking-[0.2em] font-mono">THE GAP</span>
        <blockquote className="border-l-4 border-amber-500 pl-4">
          <span className="text-white/40">Line one</span>
          <span className="text-white/60">Line two</span>
          <span className="text-white/50">Line three</span>
        </blockquote>
        <div className="rounded-xl border p-4"><span>99.99%</span></div>
        <div className="rounded-xl border p-4"><span>12B+</span></div>
      </motion.section>
    </main>
  );
}
"""

CLEAN_PRODUCT_UI = """
// Real code comment: quietMode avoids real-time log spam and 99.99% fallback
/* Another comment: Instrument Serif and #F4F1EA should not trigger here */
import { ArrowRight } from "lucide-react";

export function ServiceSettings({ healthy, quietMode }: { healthy: boolean; quietMode: boolean }) {
  const realTimeEndpoint = "https://api.example.com/v1/health";
  return (
    <main className="bg-white text-slate-900">
      <header className="border-b pb-4">
        <h1>Service health settings</h1>
        <p>Configure alert thresholds for real-time webhook delivery.</p>
      </header>
      <section className="mt-6 space-y-4">
        <div className="rounded-lg border p-4">
          <span className="inline-block h-2 w-2 rounded-full bg-emerald-600" />
          <span>{healthy ? "Connected" : "Degraded"}</span>
          <code>{realTimeEndpoint}</code>
        </div>
        <button type="submit">Save changes</button>
        <a href="/next" className="btn rounded px-3 py-1">Next page <ArrowRight /></a>
      </section>
    </main>
  );
}
"""


class DesignSlopScanTests(unittest.TestCase):
    def test_stacked_ai_landing_reaches_high_stack(self) -> None:
        report = scanner.scan_text(STACKED_AI_LANDING, "LandingPage.tsx", ".tsx")
        cats = report.indicator_categories
        expected = {
            "instrument-serif",
            "cream-background",
            "blurry-hero-glow",
            "gradient-background",
            "pulsing-green-dot",
            "pill-above-headline",
            "negative-kerning",
            "headline-single-italic",
            "all-caps-subtitles",
            "ui-copy-real",
            "ui-copy-quiet",
            "button-arrow-spam",
            "sparkle-icons",
            "interpunct-density",
            "scroll-fade-repeat",
            "eyebrow-overuse",
            "code-breadcrumbs",
            "two-word-period-headline",
            "periods-in-titles",
            "three-icon-card-row",
            "squircle-icon-tiles",
            "numbered-sections",
            "colored-left-border",
            "multi-opacity-text",
            "made-up-stats",
            "card-wrapping-density",
            "excessive-mono",
        }
        missing = expected - cats
        self.assertEqual(missing, set(), f"Missed expected categories: {missing}")
        self.assertEqual(scanner.stack_level(len(cats)), "HIGH")

    def test_clean_product_ui_stays_low_and_ignores_comments(self) -> None:
        report = scanner.scan_text(CLEAN_PRODUCT_UI, "ServiceSettings.tsx", ".tsx")
        self.assertEqual(report.indicator_categories, set(), f"Unexpected findings: {report.findings}")
        self.assertEqual(scanner.stack_level(len(report.indicator_categories)), "LOW")

    def test_route_aggregation_catches_split_components(self) -> None:
        hero = """
        <section>
          <span className="text-xs uppercase tracking-widest">OVERVIEW</span>
          <h1>Ship faster.</h1>
          <button>Start <ArrowRight /></button>
        </section>
        """
        features = """
        <section>
          <span className="text-xs uppercase tracking-widest">FEATURES</span>
          <h2>Built right.</h2>
          <button>Docs <ArrowRight /></button>
        </section>
        """
        pricing = """
        <section>
          <span className="text-xs uppercase tracking-widest">PRICING</span>
          <button>Buy <ArrowUpRight /></button>
        </section>
        """
        reports = [
            scanner.scan_text(hero, "Hero.tsx", ".tsx"),
            scanner.scan_text(features, "Features.tsx", ".tsx"),
            scanner.scan_text(pricing, "Pricing.tsx", ".tsx"),
        ]
        # Each single file has 0 findings on its own because each has only 1 eyebrow / 1 arrow button
        self.assertEqual(sum(len(r.indicator_categories) for r in reports), 0)
        cats, route_findings = scanner.aggregate_route(reports)
        self.assertIn("eyebrow-overuse", cats)
        self.assertIn("button-arrow-spam", cats)
        self.assertIn("periods-in-titles", cats)
        self.assertTrue(any(f.severity == scanner.Severity.STACK for f in route_findings))

    def test_placeholder_artifact_is_tell(self) -> None:
        snippet = "<p>Trusted by Acme Corp and Jane Doe.</p>"
        report = scanner.scan_text(snippet, "Proof.tsx", ".tsx")
        tells = [f for f in report.findings if f.severity == scanner.Severity.TELL]
        self.assertEqual(len(tells), 2)

    def test_cli_json_and_exit_code(self) -> None:
        script = Path(__file__).resolve().parent / "design_slop_scan.py"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "page.tsx"
            p.write_text(STACKED_AI_LANDING, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(script), "--json", str(p)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["route_stack_level"], "HIGH")
            self.assertEqual(data["files_scanned"], 1)


if __name__ == "__main__":
    unittest.main()

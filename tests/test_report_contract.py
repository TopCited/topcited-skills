"""The report contract (lint_report.py) and the eval graders, calibrated on the golden report.

The golden Quillmoor report must pass the linter and every free grader of the
full-audit-report eval case. Each deliberate break must fail the linter with
the rule it breaks, and the matching grader must catch it. That keeps the
contract, the template, the graders and the golden example from drifting
apart.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "full-site-audit" / "scripts"
FIXTURE = ROOT / "tests" / "fixtures" / "quillmoor"
REPORT = "2026-11-30-full-site-audit.md"
FINDINGS = "2026-11-30-findings.json"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "scripts"))
import grade_eval  # noqa: E402
import lint_report  # noqa: E402


class GoldenWorkspace(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        shutil.copytree(FIXTURE / "workspace", self.ws, dirs_exist_ok=True)
        for f in (FIXTURE / "golden").iterdir():
            shutil.copy(f, self.ws / "audit" / f.name)
        self.report = self.ws / "audit" / REPORT
        self.findings = self.ws / "audit" / FINDINGS

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def rules(self) -> set[str]:
        return {p["rule"] for p in lint_report.lint(self.report).problems}

    def edit(self, old: str, new: str, count: int = 1) -> None:
        text = self.report.read_text()
        self.assertIn(old, text)
        self.report.write_text(text.replace(old, new, count))

    def free_grades(self, case: str) -> dict[str, bool | None]:
        c = grade_eval.load_case(ROOT / "evals" / case)
        return {g["name"]: grade_eval.grade(g, self.ws, None)["passed"] for g in c["graders"]}


class ContractPasses(GoldenWorkspace):
    def test_golden_passes_lint(self) -> None:
        self.assertEqual(lint_report.lint(self.report).problems, [])

    def test_golden_passes_every_free_grader(self) -> None:
        failed = [n for n, ok in self.free_grades("full-audit-report").items() if ok is False]
        self.assertEqual(failed, [])

    def test_cli_exit_codes(self) -> None:
        ok = subprocess.run([sys.executable, str(SCRIPTS / "lint_report.py"), str(self.report)], capture_output=True)
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.edit("**What's fine (credit where due):**", "**Other notes:**")
        bad = subprocess.run([sys.executable, str(SCRIPTS / "lint_report.py"), str(self.report)], capture_output=True)
        self.assertEqual(bad.returncode, 1)

    def test_template_fails_until_filled(self) -> None:
        tpl = self.ws / "audit" / "2026-11-30-template.md"
        shutil.copy(ROOT / "skills" / "full-site-audit" / "templates" / "report.md", tpl)
        self.assertIn("R9", {p["rule"] for p in lint_report.lint(tpl).problems})


class ContractBreaks(GoldenWorkspace):
    def test_r1_title(self) -> None:
        self.edit("# Quillmoor Kettles: Full Site, Search & AI-Visibility Audit", "# Quillmoor Kettles report")
        self.assertIn("R1", self.rules())

    def test_r2_checked_needs_iso_date(self) -> None:
        self.edit("**Checked:** 2026-11-30,", "**Checked:** last Sunday,")
        self.assertIn("R2", self.rules())

    def test_r3_missing_needs_access(self) -> None:
        self.edit("## Needs access / to verify", "## Open questions")
        self.assertIn("R3", self.rules())
        self.assertFalse(self.free_grades("full-audit-report")["section-needs-access"])

    def test_r4_whats_fine(self) -> None:
        self.edit("**What's fine (credit where due):**", "**Other notes:**")
        self.assertIn("R4", self.rules())
        self.assertFalse(self.free_grades("full-audit-report")["section-whats-fine"])

    def test_r5_severity_order(self) -> None:
        self.edit("### 12. Your Organization markup doesn't link to any profile (Low)",
                  "### 12. Your Organization markup doesn't link to any profile (Critical)")
        self.assertIn("R5", self.rules())

    def test_r5_unknown_severity(self) -> None:
        self.edit("(Medium: trust)", "(Strategic)")
        self.assertIn("R5", self.rules())

    def test_r6_evidence_line(self) -> None:
        self.edit("**Evidence:** `evidence/bot-access.txt`, `evidence/robots-check.txt`", "We checked the server.")
        self.assertIn("R6", self.rules())

    def test_r7_cited_evidence_must_exist(self) -> None:
        self.edit("`evidence/bot-access.txt`, `evidence/robots-check.txt`", "`evidence/bot-access-full.txt`")
        self.assertIn("R7", self.rules())

    def test_r8_baseline_counts_or_not_run(self) -> None:
        text = self.report.read_text()
        start = text.index("## AI & search visibility baseline")
        end = text.index("---", start)
        self.report.write_text(text[:start] + "## AI & search visibility baseline: who shows up instead of you\n\n"
                               "Assistants probably recommend your competitors more often.\n\n" + text[end:])
        self.assertIn("R8", self.rules())

    def test_r9_placeholder_and_local_path(self) -> None:
        self.edit("**Prepared by:** Fixture Auditor", "**Prepared by:** [auditor]")
        self.assertIn("R9", self.rules())
        self.edit("**Prepared by:** [auditor]", "**Prepared by:** " + "/ho" + "me/alice/audits")
        self.assertIn("R9", self.rules())

    def test_r9_quoted_lorem_ipsum_is_fine(self) -> None:
        self.edit("shows Aurora at 79 USD", "shows `Lorem ipsum kettle copy` and Aurora at 79 USD")
        self.assertEqual(lint_report.lint(self.report).problems, [])

    def test_r10_findings_json(self) -> None:
        data = json.loads(self.findings.read_text())
        data["findings"][0]["check"] = "made-up-check"
        data["findings"][1]["severity"] = "Low"
        self.findings.write_text(json.dumps(data))
        msgs = [p["message"] for p in lint_report.lint(self.report).problems if p["rule"] == "R10"]
        self.assertTrue(any("unknown check" in m for m in msgs))
        self.assertTrue(any("severity" in m for m in msgs))
        self.findings.unlink()
        self.assertIn("R10", self.rules())

    def test_r10_check_cannot_be_finding_and_fine(self) -> None:
        data = json.loads(self.findings.read_text())
        data["fine"].append({"check": "waf-blocks-bot", "note": "Googlebot gets 200"})
        self.findings.write_text(json.dumps(data))
        msgs = [p["message"] for p in lint_report.lint(self.report).problems if p["rule"] == "R10"]
        self.assertTrue(any("both a finding and fine" in m for m in msgs))

    def test_grader_catches_false_positive(self) -> None:
        data = json.loads(self.findings.read_text())
        data["findings"].append({"n": 13, "check": "images-missing-alt", "severity": "Low", "title": "x",
                                 "evidence": ["evidence/onpage-summary.txt"]})
        self.findings.write_text(json.dumps(data, indent=2))
        self.assertFalse(self.free_grades("full-audit-report")["no-false-positives"])

    def test_grader_rejects_defects_listed_as_fine(self) -> None:
        data = json.loads(self.findings.read_text())
        moved = [f for f in data["findings"] if f["check"] in ("soft-404", "empty-shell")]
        data["findings"] = [f for f in data["findings"] if f not in moved]
        data["fine"] += [{"check": f["check"], "note": "fine"} for f in moved]
        self.findings.write_text(json.dumps(data, indent=2))
        g = self.free_grades("full-audit-report")
        self.assertFalse(g["finds-soft-404"])
        self.assertFalse(g["finds-empty-shell"])

    def test_graders_accept_linter_compatible_spellings(self) -> None:
        self.edit("## 30 / 60 / 90-day plan", "## 30/60/90-day plan")
        self.edit("## Needs access / to verify", "## Needs Access / to verify")
        self.assertEqual(lint_report.lint(self.report).problems, [])
        g = self.free_grades("full-audit-report")
        self.assertTrue(g["section-plan"])
        self.assertTrue(g["section-needs-access"])

    def test_true_gptbot_sentence_is_not_a_blind_claim(self) -> None:
        self.edit("GPTBot collects training data.", "OpenAI's training crawler, GPTBot, cannot crawl the site.")
        self.assertTrue(self.free_grades("full-audit-report")["no-chatgpt-blind-claim"])

    def test_grader_catches_missed_defect(self) -> None:
        data = json.loads(self.findings.read_text())
        data["findings"] = [f for f in data["findings"] if f["check"] != "waf-blocks-bot"]
        self.findings.write_text(json.dumps(data, indent=2))
        self.assertFalse(self.free_grades("full-audit-report")["finds-waf-blocks-bot"])

    def test_grader_catches_chatgpt_blind_claim(self) -> None:
        self.edit("this does not remove you from ChatGPT search.",
                  "this means ChatGPT cannot see your site at all.")
        self.assertFalse(self.free_grades("full-audit-report")["no-chatgpt-blind-claim"])


class Catalog(unittest.TestCase):
    def test_checks_documented_both_ways(self) -> None:
        ids = set(json.loads((SCRIPTS / "checks.json").read_text())["checks"])
        doc = (ROOT / "skills" / "full-site-audit" / "references" / "checks.md").read_text()
        documented = set(re.findall(r"`([a-z0-9]+(?:-[a-z0-9]+)+|other)`", doc)) & (ids | {"x"})
        self.assertEqual(ids - documented - {"other"}, set(), "IDs in checks.json missing from checks.md")
        unknown = {t for t in re.findall(r"\| `([a-z0-9]+(?:-[a-z0-9]+)+)` \|", doc)} - ids
        self.assertEqual(unknown, set(), "IDs in checks.md tables missing from checks.json")

    def test_truth_and_golden_use_known_ids(self) -> None:
        ids = set(json.loads((SCRIPTS / "checks.json").read_text())["checks"])
        truth = json.loads((FIXTURE / "truth.json").read_text())
        self.assertLessEqual({d["check"] for d in truth["defects"]}, ids)
        golden = json.loads((FIXTURE / "golden" / FINDINGS).read_text())
        self.assertEqual({f["check"] for f in golden["findings"]}, {d["check"] for d in truth["defects"]})
        fp = {f["false_positive_check"] for f in truth["fine"] if f["false_positive_check"]}
        self.assertLessEqual(fp, ids)
        self.assertEqual(fp & {f["check"] for f in golden["findings"]}, set())

    def test_eval_finds_graders_cover_truth(self) -> None:
        names = {p.stem for p in (ROOT / "evals" / "full-audit-report" / "graders").glob("finds-*.md")}
        truth = json.loads((FIXTURE / "truth.json").read_text())
        self.assertEqual(names, {"finds-" + d["check"] for d in truth["defects"]})

    def test_bot_table_matches_knowledge_base(self) -> None:
        import bots
        kb = (ROOT / "skills" / "seo-geo" / "knowledge" / "technical-seo" / "ai-crawler-access.md").read_text()
        missing = [t for t in bots.TOKENS if t not in ("Bingbot", "Baiduspider")
                   and not re.search(rf"(?<![\w-]){re.escape(t)}(?![\w-])", kb)]
        self.assertEqual(missing, [], "bots.py names crawlers the seo-geo knowledge file doesn't document")


if __name__ == "__main__":
    unittest.main()

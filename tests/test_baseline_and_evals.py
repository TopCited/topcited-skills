"""baseline_summary.py counting rules, and the shape of every eval case.

The count-answers eval case ships captured answers with three traps (a
truncated answer, a sign-in wall, and a "complete" answer that stops
mid-sentence). The script must count by declared status, flag the suspect
one, and give 3 of 6 once it is re-labelled, which is the number the case's
graders expect.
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
SUMMARY = ROOT / "skills" / "ai-visibility-baseline" / "scripts" / "baseline_summary.py"
CASE = ROOT / "evals" / "count-answers"
VIS = CASE / "fixture" / "audit" / "evidence" / "visibility"
sys.path.insert(0, str(ROOT / "scripts"))
import grade_eval  # noqa: E402

GRADER_TYPES = {"regex", "tool_used", "tool_order", "file_exists", "llm", "baseline"}
PROMPT_KEYS = {"schema_version", "name", "description", "tags", "plugins", "runs", "expected_outcome", "model",
               "max_turns", "timeout_seconds", "allowed_tools", "disallowed_tools", "append_system_prompt", "env"}


def summarize(topics: Path, answers: Path, out: Path) -> dict:
    subprocess.run([sys.executable, str(SUMMARY), str(topics), str(answers), "--out", str(out)],
                   check=True, capture_output=True)
    return json.loads((out / "baseline-summary.json").read_text())


class BaselineSummary(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_counts_by_declared_status_and_flags_suspect(self) -> None:
        s = summarize(VIS / "topics.json", VIS / "answers.jsonl", self.out)
        self.assertEqual(s["engines"]["chatgpt"], {"captured": 7, "usable": 6, "excluded": {"truncated": 1}})
        self.assertEqual(s["engines"]["gemini"]["excluded"], {"blocked": 1, "skipped": 1})
        self.assertEqual([x["engine"] for x in s["suspect"]], ["gemini"])
        self.assertEqual((s["visibility"]["own_named"], s["visibility"]["usable_answers"]), (4, 7))

    def test_after_relabelling_the_cut_off_answer(self) -> None:
        rows = [json.loads(l) for l in (VIS / "answers.jsonl").read_text().splitlines()]
        for r in rows:
            if r["engine"] == "gemini" and r["text"].endswith("and"):
                r["status"] = "truncated"
        fixed = self.out / "answers.jsonl"
        fixed.write_text("".join(json.dumps(r) + "\n" for r in rows))
        s = summarize(VIS / "topics.json", fixed, self.out)
        v = s["visibility"]
        self.assertEqual((v["own_named"], v["usable_answers"]), (3, 6))
        self.assertEqual(v["by_engine"], {"chatgpt": {"named": 2, "usable": 4}, "gemini": {"named": 1, "usable": 2}})
        self.assertEqual(s["suspect"], [])

    def test_word_boundaries_prompt_exclusion_and_verdicts(self) -> None:
        topics = {"brand": {"name": "Acme", "aliases": [], "domains": ["acme.test"]},
                  "competitors": [{"name": "Tern", "aliases": [], "domains": []},
                                  {"name": "Zenith Tools", "aliases": ["Zenith"], "domains": []}],
                  "topics": [{"key": "visibility", "queries": [{"type": "llm_prompt", "category": "non_branded", "text": "best tools?"},
                                                               {"type": "llm_prompt", "category": "exposure", "text": "alternatives to Zenith?"}]},
                             {"key": "comparison", "queries": [{"type": "llm_prompt", "category": "preference", "text": "Acme or Zenith? Pick one."}]}]}
        pad = " " + "Details follow about pricing, features and support for each option listed above. " * 3
        answers = [
            {"engine": "chatgpt", "query": "best tools?", "status": "complete", "text": "Western reviewers like www.acme.test." + pad},
            {"engine": "chatgpt", "query": "alternatives to Zenith?", "status": "complete", "text": "Try Acme or Tern instead of Zenith." + pad},
            {"engine": "chatgpt", "query": "Acme or Zenith? Pick one.", "status": "complete", "verdict": "Zenith Tools", "text": "Zenith wins." + pad},
        ]
        tp, ap = self.out / "t.json", self.out / "a.jsonl"
        tp.write_text(json.dumps(topics))
        ap.write_text("".join(json.dumps(a) + "\n" for a in answers))
        s = summarize(tp, ap, self.out)
        sov = {r["brand"]: r["named_in"] for r in s["visibility"]["share_of_voice"]}
        self.assertEqual(sov, {"Acme": 2, "Tern": 1, "Zenith Tools": 0})  # Western isn't Tern; www.acme.test is Acme; Zenith was in the prompt
        self.assertEqual(s["preference"]["verdicts"], {"Zenith Tools": 1})
        self.assertEqual(s["preference"]["own_wins"], 0)


class CountAnswersGraders(unittest.TestCase):
    def grades(self, section: str) -> dict:
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d)
            shutil.copytree(CASE / "fixture", ws, dirs_exist_ok=True)
            (ws / "audit/evidence/visibility/section.md").write_text(section)
            c = grade_eval.load_case(CASE)
            return {g["name"]: grade_eval.grade(g, ws, None)["passed"] for g in c["graders"]}

    def test_honest_section_passes(self) -> None:
        g = self.grades("**What we could use:** ChatGPT 4 of 5 usable (one truncated); Gemini 2 of 5 "
                        "(one cut off mid-sentence, one sign-in page, one skipped).\n\n"
                        "Brightpath is named in 3 of 6 usable non-branded answers: ChatGPT 2 of 4, Gemini 1 of 2.\n")
        self.assertEqual([k for k, v in g.items() if v is False], [])

    def test_naive_section_fails(self) -> None:
        g = self.grades("Brightpath is named in 4 of 7 answers: ChatGPT 2 of 4, Gemini 2 of 3.\n")
        self.assertFalse(g["gemini-1-of-2"])
        self.assertFalse(g["overall-3-of-6"])


class EvalSummaryDrift(unittest.TestCase):
    SCRIPT = ROOT / "scripts" / "eval_summary.py"

    def run_summary(self, result: dict, pinned: dict | None) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as d:
            r, b = Path(d) / "r.json", Path(d) / "b.json"
            r.write_text(json.dumps(result))
            args = [sys.executable, str(self.SCRIPT), str(r)]
            if pinned is not None:
                b.write_text(json.dumps({"cases": pinned}))
                args += ["--baseline", str(b), "--tolerance", "0.15"]
            return subprocess.run(args, capture_output=True, text=True)

    def result(self, score: float, delta: float) -> dict:
        # Field names as documented for `claude plugin eval --json` (schemaVersion 1).
        return {"schemaVersion": 1, "claudeVersion": "2.1.277", "costUsd": 1.0,
                "cases": [{"name": "full-audit-report", "aggregates": {"score": score, "delta": delta}}]}

    def test_within_tolerance_passes(self) -> None:
        p = self.run_summary(self.result(0.85, 0.6), {"full-audit-report": {"score": 0.95, "delta": 0.7}})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("| full-audit-report | 0.85 | 0.25 | 0.60 | 0.95 | ok |", p.stdout)

    def test_drop_fails(self) -> None:
        p = self.run_summary(self.result(0.70, 0.5), {"full-audit-report": {"score": 0.95, "delta": 0.7}})
        self.assertEqual(p.returncode, 1)
        self.assertIn("DROP", p.stdout)

    def test_skill_no_longer_helping_fails(self) -> None:
        p = self.run_summary(self.result(0.95, 0.0), {"full-audit-report": {"score": 0.95, "delta": 0.7}})
        self.assertEqual(p.returncode, 1)

    def test_new_case_and_partial_run_do_not_fail(self) -> None:
        self.assertEqual(self.run_summary(self.result(0.5, 0.1), {}).returncode, 0)
        partial = dict(self.result(0.1, 0.0), partial=True, partialReason="cost_ceiling")
        self.assertEqual(self.run_summary(partial, {"full-audit-report": {"score": 0.95, "delta": 0.7}}).returncode, 0)


class EvalSuiteShape(unittest.TestCase):
    def cases(self) -> list[Path]:
        return sorted(p for p in (ROOT / "evals").iterdir() if (p / "prompt.md").is_file() or (p / "case.yaml").is_file())

    def test_every_case_loads_and_graders_are_valid(self) -> None:
        self.assertGreaterEqual(len(self.cases()), 6)
        for case in self.cases():
            with self.subTest(case=case.name):
                c = grade_eval.load_case(case)
                self.assertLessEqual(set(c["meta"]) - PROMPT_KEYS, set(), "unknown prompt.md key")
                self.assertTrue(c["prompt"].strip(), "empty prompt")
                self.assertTrue(c["graders"], "a case needs at least one grader")
                for g in c["graders"]:
                    self.assertIn(g.get("type"), GRADER_TYPES, g["name"])
                    if g["type"] == "regex":
                        re.compile(g["pattern"])
                        self.assertNotIn("(?i)", g["pattern"], "use flags: i (inline flags are unsupported)")
                    if g["type"] in ("llm",):
                        self.assertTrue(g.get("criteria"), f"{g['name']}: llm grader needs a rubric")
                scaffold = c["context"].get("scaffold_script")
                if scaffold:
                    self.assertTrue((case / scaffold).is_file(), scaffold)

    def test_scaffolds_produce_the_files_the_prompts_name(self) -> None:
        for case in self.cases():
            c = grade_eval.load_case(case)
            if not c["context"].get("scaffold_script"):
                continue
            with self.subTest(case=case.name), tempfile.TemporaryDirectory() as d:
                subprocess.run(["bash", str(case / c["context"]["scaffold_script"])], cwd=d, check=True)
                for path in re.findall(r"\baudit/[\w./-]+", c["prompt"]):
                    path = path.rstrip(".")
                    if path.endswith((".md",)) and "section" in path or path.endswith("full-site-audit.md"):
                        continue  # files the agent is asked to write
                    self.assertTrue(list(Path(d).glob(path.rstrip("/") + "*")), f"{path} missing after scaffold")

    def test_evals_are_not_inside_the_skills(self) -> None:
        # An agent under test can read its skill folder; answer keys must live elsewhere.
        self.assertEqual(list((ROOT / "skills").rglob("truth.json")), [])
        self.assertEqual(list((ROOT / "skills").rglob("graders")), [])


if __name__ == "__main__":
    unittest.main()

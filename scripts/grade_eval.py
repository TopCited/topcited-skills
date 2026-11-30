#!/usr/bin/env python3
"""Apply an eval case's deterministic graders to a workspace any agent produced.

    python3 scripts/grade_eval.py evals/full-audit-report path/to/workspace [--last-message reply.txt] [--json]

`claude plugin eval` runs the suite for Claude Code. This script lets you grade
the same cases for any agent (Codex, a subagent, a human): run the case's
prompt in a copy of its scaffolded workspace, then point this at the result.
It is also how CI calibrates the graders: the golden workspace must pass and
deliberately broken ones must fail (tests/test_report_contract.py, tests/test_baseline_and_evals.py).

Grader support:
  regex        target: last_message or { source: file, path } (match: contains,
               not_contains, count:N; flags: i, m, s)
  file_exists  path glob relative to the workspace (exists: true/false)
  tool_used, tool_order, llm, baseline
               reported as "skipped" (they need the run's transcript or a judge);
               `claude plugin eval` scores them
Needs PyYAML (pip install pyyaml).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

FREE = {"regex", "file_exists"}


def frontmatter(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}, text
    _, fm, body = text.split("---", 2)
    return yaml.safe_load(fm) or {}, body.strip()


def load_case(case: Path) -> dict:
    meta, prompt = ({}, "")
    if (case / "prompt.md").is_file():
        meta, prompt = frontmatter(case / "prompt.md")
    yaml_case = yaml.safe_load((case / "case.yaml").read_text()) if (case / "case.yaml").is_file() else {}
    graders = list(yaml_case.get("graders") or [])
    for g in sorted((case / "graders").glob("*.md")):
        gm, body = frontmatter(g)
        gm.setdefault("name", g.stem)
        if gm.get("type") in ("llm", "baseline") and body:
            gm.setdefault("criteria", body)
        graders.append(gm)
    return {"name": yaml_case.get("name") or case.name, "meta": meta, "prompt": prompt,
            "context": yaml_case.get("context") or {}, "graders": graders}


def py_flags(flags: str) -> int:
    out = 0
    for ch in flags or "":
        out |= {"i": re.I, "m": re.M, "s": re.S}.get(ch, 0)
    return out


def grade(g: dict, workspace: Path, last_message: str | None) -> dict:
    kind = g.get("type")
    res = {"name": g["name"], "type": kind, "weight": g.get("weight", 1)}
    if kind == "file_exists":
        hits = list(workspace.glob(g["path"]))
        want = g.get("exists", True)
        res["passed"] = bool(hits) == want
        res["why"] = f"{len(hits)} match(es) for {g['path']}"
        return res
    if kind == "regex":
        target = g.get("target", "last_message")
        if isinstance(target, dict) and target.get("source") == "file":
            f = workspace / target["path"]
            if not f.is_file():
                res.update(passed=False, why=f"{target['path']} does not exist")
                return res
            text = f.read_text(encoding="utf-8", errors="replace")
        elif target == "last_message":
            if last_message is None:
                res.update(passed=None, why="needs --last-message")
                return res
            text = last_message
        else:
            res.update(passed=None, why=f"target {target!r} needs the transcript")
            return res
        n = len(re.findall(g["pattern"], text, py_flags(g.get("flags", ""))))
        match = str(g.get("match", "contains"))
        if match == "not_contains":
            res["passed"] = n == 0
        elif match.startswith("count:"):
            res["passed"] = n == int(match.split(":", 1)[1])
        else:
            res["passed"] = n > 0
        res["why"] = f"{n} match(es)"
        return res
    res.update(passed=None, why="needs the transcript or a judge (scored by claude plugin eval)")
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="Grade a workspace against an eval case's free graders.")
    ap.add_argument("case", type=Path)
    ap.add_argument("workspace", type=Path)
    ap.add_argument("--last-message", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    case = load_case(args.case)
    last = args.last_message.read_text(encoding="utf-8") if args.last_message else None
    results = [grade(g, args.workspace, last) for g in case["graders"]]
    scored = [r for r in results if r["passed"] is not None]
    total = sum(r["weight"] for r in scored)
    score = sum(r["weight"] for r in scored if r["passed"]) / total if total else 0.0
    if args.json:
        print(json.dumps({"case": case["name"], "score": round(score, 3), "results": results}, indent=1))
    else:
        print(f"{case['name']}: {score:.2f} on {len(scored)} free graders ({len(results) - len(scored)} skipped)")
        for r in results:
            mark = {True: "PASS", False: "FAIL", None: "skip"}[r["passed"]]
            print(f"  {mark}  {r['name']:32} {r['why']}")
    return 0 if all(r["passed"] is not False for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())

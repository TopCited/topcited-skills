#!/usr/bin/env python3
"""Summarize a `claude plugin eval --json` result and check it against pinned scores.

    python3 scripts/eval_summary.py evals/results/ci.json --baseline evals/baseline-scores.json
    python3 scripts/eval_summary.py evals/results/ci.json --write-baseline evals/baseline-scores.json

Prints a Markdown table (case, with-skill score, without, delta). With
--baseline, exits 1 when a case's with-skill score falls more than
--tolerance below its pinned score, or when the skill stops helping on a case
where it used to (delta <= 0 where the pinned delta was > 0). Cases missing
from the baseline are reported, not failed. --write-baseline pins the current
scores (do it deliberately, after reviewing a run, and commit the file).
Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def cases(result: dict) -> dict[str, dict]:
    out = {}
    for c in result.get("cases", []):
        name = c.get("name") or c.get("case") or c.get("id")
        agg = c.get("aggregates") or {}
        score, delta = agg.get("score"), agg.get("delta")
        without = round(score - delta, 3) if score is not None and delta is not None else None
        out[name] = {"score": score, "without": without, "delta": delta}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("result", type=Path)
    ap.add_argument("--baseline", type=Path)
    ap.add_argument("--tolerance", type=float, default=0.15)
    ap.add_argument("--write-baseline", type=Path)
    args = ap.parse_args()
    result = json.loads(args.result.read_text())
    now = cases(result)
    if result.get("partial"):
        print(f"Partial run ({result.get('partialReason')}): scores are not compared with the baseline.")
        return 0
    pinned = {}
    if args.baseline and args.baseline.is_file():
        pinned = json.loads(args.baseline.read_text()).get("cases", {})

    fmt = lambda v: "–" if v is None else f"{v:.2f}"
    lines = ["| Case | With skill | Without | Δ | Pinned | Status |", "|---|---|---|---|---|---|"]
    failed = []
    for name, c in sorted(now.items()):
        p = pinned.get(name)
        status = "new" if p is None else "ok"
        if p is not None and c["score"] is not None:
            if c["score"] < p["score"] - args.tolerance:
                status = f"DROP (> {args.tolerance:.2f} below pinned)"
            elif (p.get("delta") or 0) > 0 and c["delta"] is not None and c["delta"] <= 0:
                status = "NO LONGER HELPS (Δ ≤ 0)"
            if status != "ok":
                failed.append(name)
        lines.append(f"| {name} | {fmt(c['score'])} | {fmt(c['without'])} | {fmt(c['delta'])} | "
                     f"{fmt(p['score']) if p else '–'} | {status} |")
    meta = {k: result.get(k) for k in ("claudeVersion", "costUsd", "partial", "partialReason") if k in result}
    lines.append("")
    lines.append(f"Run: {json.dumps(meta)}")
    print("\n".join(lines))

    if args.write_baseline:
        args.write_baseline.write_text(json.dumps({
            "_comment": "Pinned with-skill scores; scripts/eval_summary.py fails CI when a case drops by more than the tolerance.",
            "claudeVersion": result.get("claudeVersion"),
            "cases": {n: {"score": c["score"], "delta": c["delta"]} for n, c in sorted(now.items())},
        }, indent=2) + "\n")
    if failed:
        print(f"\nDrift: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

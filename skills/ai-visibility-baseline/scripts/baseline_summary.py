#!/usr/bin/env python3
"""Turn captured AI answers and search results into honest baseline counts.

    python3 baseline_summary.py visibility/topics.json visibility/answers.jsonl --out visibility

Inputs (formats in references/collecting-answers.md):
  topics.json    brand, competitors (with aliases), topics and their queries
  answers.jsonl  one captured answer or result page per line

Counting rules:
  - only status "complete" answers are usable; everything else is reported
    with its reason, never silently dropped
  - "complete" answers that look cut off or walled are listed as SUSPECT for
    you to re-read; they still count until you change their status
  - a brand named in the prompt doesn't count as mentioned in that answer
  - names match on word boundaries, case-insensitively (names of 4 characters
    or fewer match case-sensitively), so a rival called "Tern" doesn't match
    "Western"; domains also match with a leading "www."
  - mention rate = answers naming the brand / usable unprompted answers
    (categories non_branded, visibility and exposure: none of them names the brand)
  - share of voice = answers naming the brand / answers-naming-any-tracked-brand
    summed over brands (an answer naming three brands counts once for each)
  - preference verdicts are never inferred: set "verdict" on the answer
    after reading it, and this script tallies them

Writes baseline-summary.txt and baseline-summary.json under --out.
Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

WALL = re.compile(r"sign in to continue|log in to continue|verify you are human|unusual traffic|enable cookies|"
                  r"something went wrong|try again later|rate limit", re.I)
VISIBILITY_CATEGORIES = {"non_branded", "visibility", "exposure"}


def brand_patterns(entry: dict) -> list[re.Pattern]:
    pats = []
    for name in [entry["name"], *entry.get("aliases", [])]:
        if name:
            flags = 0 if len(name) <= 4 else re.I
            pats.append(re.compile(r"(?<![\w.-])" + re.escape(name) + r"(?![\w-])", flags))
    for dom in entry.get("domains", []):
        if dom:
            bare = dom.lower().removeprefix("www.")
            pats.append(re.compile(r"(?<![\w-])(?:www\.)?" + re.escape(bare) + r"(?![\w-])", re.I))
    return pats


def first_pos(text: str, pats: list[re.Pattern]) -> int | None:
    hits = [m.start() for p in pats for m in [p.search(text)] if m]
    return min(hits) if hits else None


def looks_suspect(a: dict) -> str | None:
    text = (a.get("text") or "").strip()
    if len(text) < 200:
        return f"only {len(text)} characters"
    if WALL.search(text[:400]):
        return "looks like a sign-in, cookie or error wall"
    if text[-1] not in ".!?)]\"'”’…*|`" and not text.endswith(("```",)):
        return "ends mid-sentence"
    return None


def domain(url: str) -> str:
    host = urlsplit(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def main() -> int:
    ap = argparse.ArgumentParser(description="Summarize captured answers into baseline counts.")
    ap.add_argument("topics", type=Path)
    ap.add_argument("answers", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    cfg = json.loads(args.topics.read_text(encoding="utf-8"))
    own = cfg["brand"]
    brands = [own, *cfg.get("competitors", [])]
    pats = {b["name"]: brand_patterns(b) for b in brands}
    own_domains = {d.lower().removeprefix("www.") for d in own.get("domains", [])}
    query_meta = {}
    for t in cfg.get("topics", []):
        for q in t.get("queries", []):
            query_meta[q["text"]] = {"topic": t["key"], "category": q.get("category", ""), "type": q.get("type", "llm_prompt")}

    answers = [json.loads(l) for l in args.answers.read_text(encoding="utf-8").splitlines() if l.strip()]
    for a in answers:
        meta = query_meta.get(a.get("query", ""), {})
        a.setdefault("topic", meta.get("topic", "unknown"))
        a.setdefault("category", meta.get("category", ""))
        a.setdefault("type", meta.get("type", "llm_prompt"))

    llm = [a for a in answers if a["type"] != "search_keyword"]
    serp = [a for a in answers if a["type"] == "search_keyword"]
    out: dict = {"brand": own["name"], "engines": {}, "suspect": [], "unknown_queries": sorted(
        {a["query"] for a in answers if a["query"] not in query_meta})}

    by_engine: dict[str, list[dict]] = defaultdict(list)
    for a in llm:
        by_engine[a.get("engine", "unknown")].append(a)
    for engine, rows in sorted(by_engine.items()):
        statuses = Counter(r.get("status", "unknown") for r in rows)
        out["engines"][engine] = {"captured": len(rows), "usable": statuses.get("complete", 0),
                                  "excluded": {k: v for k, v in statuses.items() if k != "complete"}}
    for a in llm:
        if a.get("status") == "complete" and (why := looks_suspect(a)):
            out["suspect"].append({"engine": a.get("engine"), "query": a["query"], "why": why})

    usable = [a for a in llm if a.get("status") == "complete"]

    def mentions(a: dict) -> list[str]:
        prompt = a["query"]
        named = []
        for b in brands:
            if first_pos(prompt, pats[b["name"]]) is not None:
                continue  # named by the prompt, not by the engine
            pos = first_pos(a.get("text") or "", pats[b["name"]])
            if pos is not None:
                named.append((pos, b["name"]))
        return [n for _, n in sorted(named)]

    vis = [a for a in usable if a["category"] in VISIBILITY_CATEGORIES]
    vis_by_engine: dict[str, list[dict]] = defaultdict(list)
    for a in vis:
        vis_by_engine[a.get("engine", "unknown")].append(a)
    rate: dict[str, dict] = {}
    named_count: Counter = Counter()
    first_count: Counter = Counter()
    per_query = []
    for a in vis:
        m = mentions(a)
        named_count.update(set(m))
        if m:
            first_count[m[0]] += 1
        per_query.append({"engine": a.get("engine"), "query": a["query"], "named_in_order": m,
                          "own_named": own["name"] in m,
                          "own_position": (m.index(own["name"]) + 1) if own["name"] in m else None})
    for engine, rows in sorted(vis_by_engine.items()):
        n_own = sum(1 for a in rows if own["name"] in mentions(a))
        rate[engine] = {"named": n_own, "usable": len(rows)}
    total_named = sum(named_count.values())
    sov = [{"brand": b["name"], "named_in": named_count[b["name"]], "of_usable": len(vis),
            "share_of_voice": round(named_count[b["name"]] / total_named, 3) if total_named else 0.0,
            "named_first": first_count[b["name"]]} for b in brands]
    sov.sort(key=lambda r: -r["named_in"])
    out["visibility"] = {"usable_answers": len(vis), "own_named": sum(1 for q in per_query if q["own_named"]),
                         "by_engine": rate, "share_of_voice": sov, "per_query": per_query}

    branded = [a for a in usable if a["category"] in ("branded", "sentiment")]
    out["branded"] = [{"engine": a.get("engine"), "query": a["query"], "sentiment": a.get("sentiment"),
                       "alternatives_named": [n for n in mentions(a) if n != own["name"]]} for a in branded]

    pref = [a for a in usable if a["category"] == "preference"]
    verdicts = Counter(a.get("verdict") or "unread" for a in pref)
    out["preference"] = {"usable": len(pref), "verdicts": dict(verdicts),
                         "own_wins": verdicts.get(own["name"], 0),
                         "unread": [{"engine": a.get("engine"), "query": a["query"]} for a in pref if not a.get("verdict")]}

    serp_rows = []
    for a in serp:
        if a.get("status") != "complete":
            continue
        results = a.get("results") or []
        own_rank = next((r.get("rank", i + 1) for i, r in enumerate(results) if domain(r.get("url", "")) in own_domains), None)
        serp_rows.append({"engine": a.get("engine"), "query": a["query"], "own_rank": own_rank,
                          "top3": [domain(r.get("url", "")) for r in results[:3]],
                          "ai_overview": a.get("ai_overview")})
    out["search"] = {"usable": len(serp_rows), "own_on_page": sum(1 for r in serp_rows if r["own_rank"]),
                     "rows": serp_rows, "excluded": dict(Counter(a.get("status") for a in serp if a.get("status") != "complete"))}

    dest = args.out or args.answers.parent
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "baseline-summary.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    L = [f"# baseline summary for {own['name']} ({len(answers)} captured: {len(llm)} answers, {len(serp)} result pages)"]
    for engine, e in out["engines"].items():
        exc = ", ".join(f"{v} {k}" for k, v in e["excluded"].items()) or "none"
        L.append(f"{engine}: {e['usable']} of {e['captured']} answers usable (excluded: {exc})")
    if out["suspect"]:
        L.append(f"SUSPECT 'complete' answers to re-read ({len(out['suspect'])}):")
        L += [f"   {s['engine']}: {s['why']} | {s['query'][:70]}" for s in out["suspect"]]
    v = out["visibility"]
    L.append(f"non-branded visibility: {own['name']} named in {v['own_named']} of {v['usable_answers']} usable "
             "answers (prompts that don't name it)")
    for engine, r in v["by_engine"].items():
        L.append(f"   {engine}: {r['named']} of {r['usable']}")
    L.append("share of voice (answers naming each brand; brands named in the prompt excluded):")
    for r in v["share_of_voice"]:
        L.append(f"   {r['brand']:28} named in {r['named_in']} of {r['of_usable']} | share {r['share_of_voice']:.0%} | first {r['named_first']}")
    p = out["preference"]
    L.append(f"head-to-heads: {p['usable']} usable, verdicts {p['verdicts']}"
             + (f" ({len(p['unread'])} not read yet: set 'verdict')" if p["unread"] else ""))
    s = out["search"]
    L.append(f"search: own site on page in {s['own_on_page']} of {s['usable']} usable result pages"
             + (f" (excluded: {s['excluded']})" if s["excluded"] else ""))
    for r in s["rows"]:
        L.append(f"   {r['engine']}: {r['query'][:50]!r} own rank {r['own_rank'] or '-'} | top 3 {r['top3']}")
    if out["unknown_queries"]:
        L.append(f"WARNING: {len(out['unknown_queries'])} answer(s) for queries not in topics.json: {out['unknown_queries'][:5]}")
    (dest / "baseline-summary.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())

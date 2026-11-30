#!/usr/bin/env python3
"""Say, per crawler, what robots.txt allows: the homepage and every crawled page.

    python3 robots_check.py audit/evidence/crawl --out audit/evidence
    python3 robots_check.py --robots robots.txt --url https://example.com/   # no crawl needed

Follows RFC 9309 and Google's reading of it:
  - a crawler obeys only the most specific group that names it; it does NOT
    also inherit the rules under `User-agent: *`
  - several `User-agent` lines in a row share one group; groups for the same
    token are merged
  - the longest matching rule wins, and Allow wins a tie
  - `*` matches any run of characters and a trailing `$` anchors the end

Writes robots-check.txt (for people) and json/robots-check.json (for tools).
Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bots import BOTS, purpose  # noqa: E402
from evidence_io import crawl_meta, crawl_records  # noqa: E402


def parse(text: str) -> list[dict]:
    """Return groups: [{"agents": [lowercase tokens], "rules": [(allow, pattern)]}]."""
    groups: list[dict] = []
    current: dict | None = None
    last_was_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (s.strip() for s in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if current is None or not last_was_agent:
                current = {"agents": [], "rules": []}
                groups.append(current)
            current["agents"].append(value.lower())
            last_was_agent = True
        elif key in ("allow", "disallow"):
            last_was_agent = False
            if current is None:
                continue  # rules before any User-agent line are ignored
            if value:  # an empty Disallow means "nothing is disallowed"
                current["rules"].append((key == "allow", value))
        # Sitemap, Crawl-delay and unknown lines neither end nor start a group.
    return groups


def rules_for(groups: list[dict], token: str) -> tuple[str, list[tuple[bool, str]]]:
    tok = token.lower()
    specific = [g for g in groups if tok in g["agents"]]
    if specific:
        return "specific", [r for g in specific for r in g["rules"]]
    star = [g for g in groups if "*" in g["agents"]]
    if star:
        return "*", [r for g in star for r in g["rules"]]
    return "none", []


def pattern_matches(pattern: str, path: str) -> bool:
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    regex = "".join(".*" if ch == "*" else re.escape(ch) for ch in unquote(body))
    return re.match(regex + ("$" if anchored else ""), path) is not None


def decide(rules: list[tuple[bool, str]], url: str) -> tuple[bool, str | None]:
    parts = urlsplit(url)
    path = unquote(parts.path or "/") + (("?" + parts.query) if parts.query else "")
    best: tuple[int, bool, str] | None = None
    for allow, pat in rules:
        if pattern_matches(pat, path):
            length = len(pat)
            if best is None or length > best[0] or (length == best[0] and allow and not best[1]):
                best = (length, allow, pat)
    if best is None:
        return True, None
    return best[1], ("Allow: " if best[1] else "Disallow: ") + best[2]


def main() -> int:
    ap = argparse.ArgumentParser(description="Per-crawler robots.txt verdicts.")
    ap.add_argument("crawl_dir", nargs="?", help="crawl output folder (crawl.jsonl, text/robots.txt)")
    ap.add_argument("--robots", help="robots.txt file (default: <crawl_dir>/text/robots.txt)")
    ap.add_argument("--url", action="append", default=[], help="URL to check (repeatable); default: crawled 200 pages")
    ap.add_argument("--out", default=None, help="evidence folder to write into (default: parent of crawl_dir)")
    args = ap.parse_args()
    if not args.crawl_dir and not args.robots:
        ap.error("give a crawl folder or --robots")
    crawl = Path(args.crawl_dir) if args.crawl_dir else None
    robots_path = Path(args.robots) if args.robots else crawl / "text" / "robots.txt"
    # utf-8-sig: a byte-order mark must not swallow the first User-agent line.
    text = robots_path.read_text(encoding="utf-8-sig", errors="replace") if robots_path.is_file() else ""
    urls = list(args.url)
    home = None
    robots_status = 200 if text else None
    if crawl:
        meta = crawl_meta(crawl)
        home = meta.get("start_url")
        robots_status = (meta.get("robots") or {}).get("status", robots_status)
        try:
            for r in crawl_records(crawl):
                if r.get("status") == 200 and "title" in r and not r.get("is_probe"):
                    urls.append(r["url"])
        except FileNotFoundError:
            print(f"warning: no crawl records in {crawl}; checking the homepage only", file=sys.stderr)
    home = home or (urls[0] if urls else "/")
    urls = list(dict.fromkeys([home] + urls))
    # RFC 9309 / Google: a 5xx or 429 on robots.txt means "disallow everything" until it recovers;
    # other 4xx mean "no restrictions".
    unreachable = robots_status is not None and (robots_status >= 500 or robots_status == 429)
    groups = [{"agents": ["*"], "rules": [(False, "/")]}] if unreachable else parse(text)
    star_rules = rules_for(groups, "*")[1]

    result = {"robots_file": robots_path.name, "robots_status": robots_status,
              "robots_unreachable": unreachable, "robots_found": bool(text), "home": home,
              "pages_checked": len(urls), "bots": []}
    state = ("UNREACHABLE (HTTP %s): crawlers treat this as disallow-all" % robots_status if unreachable
             else "found" if text else "NO robots.txt: everything allowed")
    lines = [f"# robots.txt verdicts ({state}), "
             f"{len(urls)} URL(s) checked", "# bot | purpose | group used | homepage | pages blocked | deciding rule"]
    for token, operator, purp, _ in BOTS:
        if purp == "browser":
            continue
        group, rules = rules_for(groups, token)
        home_ok, home_rule = decide(rules, home)
        blocked = [u for u in urls if not decide(rules, u)[0]]
        not_inherited = [f"{'Allow' if a else 'Disallow'}: {p}" for a, p in star_rules
                         if group == "specific" and (a, p) not in rules]
        entry = {"bot": token, "operator": operator, "purpose": purpose(token), "group": group,
                 "homepage_allowed": home_ok, "homepage_rule": home_rule,
                 "pages_blocked": len(blocked), "blocked_examples": blocked[:10],
                 "star_rules_not_inherited": not_inherited}
        result["bots"].append(entry)
        lines.append(f"{token:18} {purp:8} {group:9} {'allowed' if home_ok else 'BLOCKED':8} "
                     f"{len(blocked):>4}/{len(urls):<4} {home_rule or '-'}")
    out = Path(args.out) if args.out else (crawl.parent if crawl else Path("."))
    (out / "json").mkdir(parents=True, exist_ok=True)
    (out / "json" / "robots-check.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    (out / "robots-check.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())

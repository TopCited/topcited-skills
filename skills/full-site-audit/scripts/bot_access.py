#!/usr/bin/env python3
"""Fetch a few URLs as each crawler User-Agent and compare with a normal browser.

    python3 bot_access.py https://www.example.com/ https://www.example.com/pricing --out audit/evidence

For every URL x User-Agent it records status, bytes, time to first byte, the
<title>, a body hash, and signs of a bot challenge (Cloudflare `cf-mitigated`,
"Just a moment", "Attention Required", captcha pages). Each row is compared
with the Chrome row for the same URL, so a WAF that blocks or cloaks for one
bot shows up as `differs_from_browser`.

What this proves and what it doesn't: a 200 here means the server does not
filter on the User-Agent string. It does not prove what a real crawler gets
from its own IP range; bot-management products verify IPs, and only server
or CDN logs show that. Say so in the report.

Writes bot-access.txt (for people) and json/bot-access.json (for tools).
Stdlib only.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bots import FETCHERS  # noqa: E402

CHALLENGE = re.compile(r"just a moment|attention required|cf-chl|challenge-platform|captcha|verify you are human", re.I)
TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def fetch(url: str, ua: str, timeout: float) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/html,*/*;q=0.8",
                                               "Accept-Encoding": "gzip"})
    t0 = time.monotonic()
    try:
        try:
            r = OPENER.open(req, timeout=timeout)
            status, headers = r.status, {k.lower(): v for k, v in r.headers.items()}
            ttfb = time.monotonic() - t0
            body = r.read()
            r.close()
        except urllib.error.HTTPError as e:
            status, headers = e.code, {k.lower(): v for k, v in e.headers.items()}
            ttfb = time.monotonic() - t0
            body = e.read() if e.fp else b""
    except Exception as e:  # DNS, TLS, reset, timeout
        return {"status": None, "error": repr(e)[:200]}
    if headers.get("content-encoding", "").lower() == "gzip" and body[:2] == b"\x1f\x8b":
        try:
            body = gzip.decompress(body)
        except OSError:
            pass
    text = body[:200_000].decode("utf-8", errors="replace")
    m = TITLE.search(text)
    return {
        "status": status,
        "bytes": len(body),
        "ttfb_s": round(ttfb, 3),
        "title": " ".join(m.group(1).split())[:120] if m else "",
        "sha256": hashlib.sha256(body).hexdigest()[:16],
        "location": headers.get("location"),
        "cf_mitigated": headers.get("cf-mitigated"),
        "challenge": bool(CHALLENGE.search(text[:20_000])) or bool(headers.get("cf-mitigated")),
    }


def differs(row: dict, base: dict) -> list[str]:
    why = []
    if row.get("status") != base.get("status"):
        why.append(f"status {row.get('status')} vs {base.get('status')}")
    if row.get("challenge") and not base.get("challenge"):
        why.append("challenge page")
    if row.get("title") != base.get("title"):
        why.append("different title")
    b0, b1 = base.get("bytes") or 0, row.get("bytes") or 0
    if b0 and abs(b1 - b0) / b0 > 0.2:
        why.append(f"size {b1} vs {b0} bytes")
    return why


def main() -> int:
    ap = argparse.ArgumentParser(description="Compare what crawler User-Agents get with what a browser gets.")
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--out", default="audit/evidence")
    ap.add_argument("--bots", default="", help="comma-separated tokens to test (default: all)")
    ap.add_argument("--delay", type=float, default=0.3)
    ap.add_argument("--timeout", type=float, default=20)
    args = ap.parse_args()
    wanted = {b.strip().lower() for b in args.bots.split(",") if b.strip()}
    fetchers = [f for f in FETCHERS if f[2] == "browser" or not wanted or f[0].lower() in wanted]
    checked = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    bad_baselines = []
    for url in args.urls:
        base = None
        for token, operator, purpose, ua in fetchers:
            row = {"url": url, "bot": token, "operator": operator, "purpose": purpose, **fetch(url, ua, args.timeout)}
            if purpose == "browser":
                if row.get("status") != 200 or row.get("challenge"):
                    time.sleep(2)  # one retry: a timeout or a transient challenge would skew every comparison
                    row = {**row, **fetch(url, ua, args.timeout)}
                row["baseline_ok"] = row.get("status") == 200 and not row.get("challenge")
                if not row["baseline_ok"]:
                    bad_baselines.append(url)
                base = row
            else:
                row["differs_from_browser"] = differs(row, base or {})
            rows.append(row)
            time.sleep(args.delay)
    out = Path(args.out)
    (out / "json").mkdir(parents=True, exist_ok=True)
    (out / "json" / "bot-access.json").write_text(json.dumps(
        {"checked_utc": checked, "browser_baseline_failed": bad_baselines, "rows": rows}, indent=1), encoding="utf-8")
    lines = [
        f"# bot access check {checked}, {len(args.urls)} URL(s) x {len(fetchers)} User-Agents",
        "# A 200 means the server does not filter on User-Agent. It does not prove what a crawler",
        "# gets from its own IP range (bot management checks IPs); only server/CDN logs show that.",
        "# bot | purpose | status | bytes | ttfb | url | differs from browser",
    ]
    for r in rows:
        diff = "; ".join(r.get("differs_from_browser") or []) or ("-" if r["purpose"] != "browser" else "(baseline)")
        status = r.get("status") if r.get("status") is not None else f"ERR {r.get('error', '')[:40]}"
        lines.append(f"{r['bot']:18} {r['purpose']:8} {status!s:>4} {r.get('bytes', 0):>8} "
                     f"{r.get('ttfb_s', 0):>6} {r['url']}  {diff}")
    blocked = sorted({r["bot"] for r in rows if r.get("differs_from_browser")})
    lines.append(f"# bots treated differently from the browser: {', '.join(blocked) or 'none'}")
    if bad_baselines:
        lines.append(f"# WARNING: the browser itself did not get a clean 200 for {bad_baselines}; comparisons on those "
                     "URLs are meaningless. Read the status column directly, or re-run from another network.")
    (out / "bot-access.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())

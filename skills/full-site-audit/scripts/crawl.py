#!/usr/bin/env python3
"""Crawl a site the way a non-JavaScript crawler sees it, and keep the evidence.

    python3 crawl.py https://www.example.com --out audit/evidence/crawl
    python3 crawl.py https://www.example.com --host shop.example.com --max-pages 1500

Seeds: the start URL, every sitemap that robots.txt names (or /sitemap.xml and
/sitemap_index.xml when it names none), any --sitemap/--seed you pass, and a
few probes (a URL that should 404, llms.txt, llms-full.txt, the http:// and
www/bare variants of the start URL). Then it follows same-site <a href> links.

Redirects of the start URL, robots.txt and sitemaps are followed (every host
on the way joins the scope). Other redirects are not followed: every hop is
its own record, and a same-site Location is queued like a link. Records are
written to crawl.jsonl as they arrive. robots.txt is recorded but not obeyed (an
audit needs to see what is blocked); keep --max-pages and --delay polite.

Writes, under --out:
  crawl.jsonl         one JSON record per fetched URL (schema in references/evidence-schema.md)
  crawl-meta.json     arguments, timing, counts, sitemaps found, schema_version
  sitemap-urls.json   every page URL the sitemaps list (deduplicated, in order)
  html/<id>.html.gz   raw HTML exactly as served
  text/<name>         robots.txt, llms*.txt and sitemap bodies

Stdlib only (Python 3.9+).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

SCHEMA_VERSION = 1
DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 site-audit/1"
)
KEEP_HEADERS = {
    "content-type", "location", "x-robots-tag", "cache-control", "last-modified",
    "content-encoding", "server", "link", "strict-transport-security", "x-powered-by",
    "content-language", "vary", "retry-after", "cf-mitigated", "cf-cache-status",
}
SKIP_EXT = re.compile(
    r"\.(?:jpe?g|png|gif|webp|avif|svg|ico|bmp|tiff?|pdf|zip|gz|rar|7z|mp4|webm|mov|mp3|wav|"
    r"woff2?|ttf|otf|eot|css|js|mjs|map|json|xml|txt|csv|xlsx?|docx?|pptx?)$",
    re.I,
)
CJK = re.compile(r"[぀-ヿ㐀-䶿一-鿿가-힯豈-﫿]")
LOC_RE = re.compile(r"<loc>\s*(?:<!\[CDATA\[)?\s*(.*?)\s*(?:\]\]>)?\s*</loc>", re.I | re.S)
META_CHARSET = re.compile(rb"""<meta[^>]+charset=["']?\s*([A-Za-z0-9_\-]+)""", re.I)
CHARSET_ALIASES = {"gb2312": "gb18030", "gbk": "gb18030", "x-gbk": "gb18030"}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def norm(url: str) -> str:
    """Strip the fragment and lowercase scheme/host; keep path and query as served."""
    p = urlsplit(url)
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", p.query, ""))


class PageParser(HTMLParser):
    """Collect the fields an audit needs from raw HTML."""

    SKIP_TEXT = {"script", "style", "noscript", "template", "svg"}
    HEAD_TAGS = {"html", "head", "title", "meta", "link", "script", "style", "base", "noscript", "template"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.title: list[str] = []
        self.meta: dict[str, list[str]] = {}
        self.links: list[dict] = []
        self.canonical: list[str] = []
        self.hreflang: list[dict] = []
        self.imgs: list[dict] = []
        self.h1: list[str] = []
        self.h2: list[str] = []
        self.jsonld_raw: list[str] = []
        self.text: list[str] = []
        self._stack: list[str] = []
        self._buf: list[str] | None = None
        self._buf_tag: str | None = None
        self._a: dict | None = None

    def handle_starttag(self, tag: str, attrs: list) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html" and a.get("lang"):
            self.lang = a["lang"]
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or a.get("http-equiv") or "").lower()
            if key:
                self.meta.setdefault(key, []).append(a.get("content", ""))
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel:
                self.canonical.append(a.get("href", ""))
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append({"hreflang": a["hreflang"], "href": a.get("href", "")})
        elif tag == "a":
            self._a = {"href": a.get("href", ""), "rel": a.get("rel") or None, "text": []}
        elif tag == "img":
            self.imgs.append({"src": a.get("src") or a.get("data-src") or "", "alt": a.get("alt")})
        elif tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._buf, self._buf_tag = [], "jsonld"
        elif tag in ("title", "h1", "h2"):
            self._buf, self._buf_tag = [], tag
        if "head" in self._stack and tag not in self.HEAD_TAGS:
            self._stack.remove("head")  # <body> or body content implies </head>, which is optional
        if tag not in ("meta", "link", "img", "br", "hr", "input", "source", "wbr"):
            self._stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if self._buf is not None and tag in ("title", "h1", "h2", "script") and (
            self._buf_tag == tag or (tag == "script" and self._buf_tag == "jsonld")
        ):
            text = "".join(self._buf).strip()
            if self._buf_tag == "jsonld":
                self.jsonld_raw.append(text)
            elif self._buf_tag == "title":
                self.title.append(" ".join(text.split()))
            elif self._buf_tag == "h1":
                self.h1.append(" ".join(text.split()))
            elif self._buf_tag == "h2":
                self.h2.append(" ".join(text.split())[:120])
            self._buf, self._buf_tag = None, None
        if tag == "a" and self._a is not None:
            self._a["text"] = " ".join("".join(self._a["text"]).split())[:80]
            self.links.append(self._a)
            self._a = None
        while self._stack:
            if self._stack.pop() == tag:
                break

    def handle_data(self, data: str) -> None:
        if self._buf is not None:
            self._buf.append(data)
        if self._a is not None:
            self._a["text"].append(data)
        if not any(t in self.SKIP_TEXT for t in self._stack) and "head" not in self._stack:
            self.text.append(data)


def decode(body: bytes, content_type: str) -> tuple[str, str]:
    m = re.search(r"charset=([\w\-]+)", content_type or "", re.I)
    charset = m.group(1).lower() if m else None
    if not charset:
        mm = META_CHARSET.search(body[:4096])
        charset = mm.group(1).decode("ascii", "ignore").lower() if mm else "utf-8"
    charset = CHARSET_ALIASES.get(charset, charset)
    try:
        return body.decode(charset, errors="replace"), charset
    except LookupError:
        return body.decode("utf-8", errors="replace"), "utf-8"


def parse_html(url: str, text: str) -> dict:
    p = PageParser()
    try:
        p.feed(text)
        p.close()
    except Exception as exc:  # malformed HTML must not kill the crawl
        return {"parse_error": repr(exc)[:200]}
    body_text = " ".join(" ".join(p.text).split())
    cjk = len(CJK.findall(body_text))
    words = len(CJK.sub(" ", body_text).split()) + cjk
    jsonld = []
    for raw in p.jsonld_raw:
        try:
            jsonld.append(json.loads(raw))
        except ValueError:
            jsonld.append({"PARSE_ERROR": True, "raw": raw[:500]})
    links = []
    for a in p.links:
        href = a["href"].strip()
        absu = None
        if href and not href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            absu = norm(urljoin(url, href))
        links.append({"href": href, "abs": absu, "text": a["text"], "rel": a["rel"]})
    robots = p.meta.get("robots", []) + p.meta.get("googlebot", [])
    canon_resolved = [norm(urljoin(url, c)) for c in p.canonical if c.strip()]
    og = {k[3:]: v for k, v in p.meta.items() if k.startswith("og:")}
    return {
        "lang": p.lang,
        "title": p.title,
        "desc": p.meta.get("description", []),
        "robots": robots,
        "canonical": p.canonical,
        "canonical_resolved": canon_resolved,
        "hreflang": p.hreflang,
        "og": og,
        "h1": p.h1,
        "h2": p.h2,
        "word_count": words,
        "cjk_chars": cjk,
        "text_sample": body_text[:3000],
        "links": links,
        "imgs": p.imgs,
        "jsonld": jsonld,
        "app_shell": words == 0,
    }


class Crawler:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.start = norm(args.url)
        root = urlsplit(self.start)
        self.hosts = {root.netloc.lower()} | {h.lower() for h in args.host}
        self.out = Path(args.out)
        (self.out / "html").mkdir(parents=True, exist_ok=True)
        (self.out / "text").mkdir(parents=True, exist_ok=True)
        self.skip = [re.compile(s) for s in args.skip]
        self.seen: set[str] = set()
        self.queue: list[tuple[str, str]] = []
        self.lock = threading.Lock()
        self.records: list[dict] = []
        self.sitemaps: list[dict] = []
        self.sitemap_urls: list[str] = []
        self._sitemap_seen: set[str] = set()
        self.sitemap_truncated = False
        self.opener = urllib.request.build_opener(NoRedirect)

    # -- fetching -----------------------------------------------------------
    def fetch(self, url: str) -> tuple[int | None, dict, bytes, int, str | None]:
        """GET without following redirects. Returns status, headers, body, ms, error."""
        req = urllib.request.Request(url, headers={
            "User-Agent": self.args.ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": self.args.accept_language,
            "Accept-Encoding": "gzip",
        })
        t0 = time.monotonic()
        last_err = None
        for attempt in range(3):
            try:
                with self.opener.open(req, timeout=self.args.timeout) as r:
                    status, headers, body = r.status, dict(r.headers.items()), r.read()
            except urllib.error.HTTPError as e:
                status, headers = e.code, dict(e.headers.items())
                try:
                    body = e.read() if e.fp else b""
                except Exception:  # truncated error bodies
                    body = b""
            except Exception as e:  # DNS, TLS, timeout, reset
                last_err = repr(e)[:300]
                time.sleep(1.5 * (attempt + 1))
                continue
            headers = {k.lower(): v for k, v in headers.items()}
            if headers.get("content-encoding", "").lower() == "gzip" and body[:2] == b"\x1f\x8b":
                try:
                    body = gzip.decompress(body)
                except OSError:
                    pass
            if status == 429 and attempt < 2:
                try:
                    wait = min(float(headers.get("retry-after", "5") or 5), 30.0)
                except ValueError:  # an HTTP-date
                    wait = 5.0
                time.sleep(wait)
                continue
            return status, headers, body, int((time.monotonic() - t0) * 1000), None
        return None, {}, b"", int((time.monotonic() - t0) * 1000), last_err

    def fetch_follow(self, url: str) -> tuple[str, int | None, dict, bytes, str | None, list[dict]]:
        """Follow up to 5 redirects. Returns final URL, status, headers, body, error, and the hops."""
        hops: list[dict] = []
        for _ in range(6):
            status, headers, body, _, err = self.fetch(url)
            loc = headers.get("location")
            if status is not None and 300 <= status < 400 and loc and len(hops) < 5:
                nxt = urljoin(url, loc)
                hops.append({"url": url, "status": status, "to": nxt})
                url = nxt
                continue
            return url, status, headers, body, err, hops
        return url, status, headers, body, err, hops

    # -- queueing -----------------------------------------------------------
    def same_site(self, url: str) -> bool:
        return urlsplit(url).netloc.lower() in self.hosts

    def wanted(self, url: str) -> bool:
        path = urlsplit(url).path
        return self.same_site(url) and not SKIP_EXT.search(path) and not any(s.search(url) for s in self.skip)

    def enqueue(self, url: str, found_from: str, force: bool = False) -> None:
        url = norm(url)
        with self.lock:
            if url in self.seen:
                return
            if not force and len(self.seen) >= self.args.max_pages:
                return
            self.seen.add(url)
            self.queue.append((url, found_from))

    # -- sitemaps and probes ------------------------------------------------
    def save_text(self, name: str, body: bytes) -> str:
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", name)[:120]
        (self.out / "text" / safe).write_bytes(body)
        return safe

    def read_sitemap(self, url: str, depth: int = 0, explicit: bool = False) -> None:
        if depth > 3 or any(s["url"] == url for s in self.sitemaps):
            return
        if not explicit and not self.same_site(url):
            self.sitemaps.append({"url": url, "status": None, "skipped": "host outside the audit's scope (add it with --host)"})
            return
        if len(self.sitemap_urls) >= self.args.max_pages * 4:
            self.sitemaps.append({"url": url, "status": None, "skipped": "enough sitemap URLs already (--max-pages)"})
            self.sitemap_truncated = True
            return
        final, status, headers, body, err, hops = self.fetch_follow(url)
        if hops and not explicit and not self.same_site(final):
            self.sitemaps.append({"url": url, "status": status, "redirects": hops,
                                  "skipped": "redirects outside the audit's scope"})
            return
        if body[:2] == b"\x1f\x8b":
            try:
                body = gzip.decompress(body)
            except OSError:
                pass
        entry = {"url": url, "status": status, "error": err, "is_index": False, "locs": 0}
        if hops:
            entry["redirects"] = hops
        self.sitemaps.append(entry)
        if status != 200:
            return
        entry["file"] = self.save_text("sitemap_" + urlsplit(url).path.strip("/"), body)
        text = body.decode("utf-8", errors="replace")
        locs = [html.unescape(m).strip() for m in LOC_RE.findall(text)]
        entry["locs"] = len(locs)
        if re.search(r"<sitemapindex", text, re.I):
            entry["is_index"] = True
            for loc in locs:
                self.read_sitemap(loc, depth + 1)
            return
        for loc in locs:
            u = norm(loc)
            if u not in self._sitemap_seen:
                self._sitemap_seen.add(u)
                self.sitemap_urls.append(u)

    def discover(self) -> dict:
        robots_url = urljoin(self.start, "/robots.txt")
        final, status, _, body, err, hops = self.fetch_follow(robots_url)
        robots = {"url": robots_url, "status": status, "error": err, "sitemaps": []}
        if hops:
            robots["redirects"] = hops
        if status == 200:
            robots["file"] = self.save_text("robots.txt", body)
            for line in body.decode("utf-8", errors="replace").splitlines():
                if line.lower().startswith("sitemap:"):
                    robots["sitemaps"].append(line.split(":", 1)[1].strip())
        for sm in self.args.sitemap:
            self.read_sitemap(sm, explicit=True)
        for sm in (robots["sitemaps"] or [urljoin(self.start, "/sitemap.xml"),
                                          urljoin(self.start, "/sitemap_index.xml")]) if not self.args.sitemap else []:
            self.read_sitemap(sm)
        return robots

    def probes(self) -> list[str]:
        root = urlsplit(self.start)
        token = hashlib.sha1((root.hostname or "").encode()).hexdigest()[:8]  # stable across ports and runs
        out = [
            urljoin(self.start, f"/this-page-should-404-{token}"),
            urljoin(self.start, "/llms.txt"),
            urljoin(self.start, "/llms-full.txt"),
        ]
        if root.scheme == "https":
            out.append(urlunsplit(("http", root.netloc, "/", "", "")))
        host = root.hostname or ""
        is_ip = re.fullmatch(r"[\d.]+|\[?[0-9a-f:]+\]?", host) is not None
        if host and not is_ip and host != "localhost" and host.count(".") >= 1:
            other = host[4:] if host.startswith("www.") else "www." + host
            port = f":{root.port}" if root.port else ""
            out.append(urlunsplit((root.scheme, other + port, "/", "", "")))
        return out

    # -- crawling -----------------------------------------------------------
    def visit(self, url: str, found_from: str) -> dict:
        if self.args.delay:
            time.sleep(self.args.delay)
        status, headers, body, ms, err = self.fetch(url)
        rec: dict = {"url": url, "found_from": found_from, "checked_utc": now(),
                     "is_probe": found_from == "seed:probe"}
        if status is None:
            rec["error"] = err
            return rec
        ctype = headers.get("content-type", "")
        rec.update({"status": status, "ms": ms, "bytes": len(body), "content_type": ctype,
                    "headers": {k: v for k, v in headers.items() if k in KEEP_HEADERS}})
        if "html" in ctype.lower() and body:
            text, charset = decode(body, ctype)
            fid = hashlib.sha1(url.encode()).hexdigest()[:12]
            with gzip.open(self.out / "html" / f"{fid}.html.gz", "wb") as fh:
                fh.write(f"<!-- fetched {url} at {rec['checked_utc']} status {status} -->\n".encode())
                fh.write(body)
            rec["file"] = f"{fid}.html.gz"
            rec["charset_used"] = charset
            rec.update(parse_html(url, text))
            if status == 200 and self.same_site(url):
                for link in rec.get("links", []):
                    if link["abs"] and self.wanted(link["abs"]) and "nofollow" not in (link["rel"] or ""):
                        self.enqueue(link["abs"], url)
        elif body and ("text/plain" in ctype or url.endswith((".txt", ".md"))):
            rec["text_file"] = self.save_text(urlsplit(url).path.strip("/") or "root.txt", body)
        loc = headers.get("location")
        if 300 <= status < 400 and loc:
            target = norm(urljoin(url, loc))
            rec["redirect_to"] = target
            if self.wanted(target):
                self.enqueue(target, url)
        return rec

    def resolve_start(self) -> list[dict]:
        """Follow the start URL's redirects; every host on the way is in scope."""
        final, status, _, _, err, hops = self.fetch_follow(self.start)
        for h in hops:
            self.hosts.add(urlsplit(h["to"]).netloc.lower())
        if hops:
            print(f"start URL redirects to {final}; auditing that (hosts: {sorted(self.hosts)})", file=sys.stderr)
            self.start = norm(final)
        if status is None:
            print(f"warning: start URL failed: {err}", file=sys.stderr)
        return hops

    def safe_visit(self, url: str, found_from: str) -> dict:
        try:
            return self.visit(url, found_from)
        except Exception as exc:  # one bad page must not lose the crawl
            return {"url": url, "found_from": found_from, "checked_utc": now(),
                    "is_probe": found_from == "seed:probe", "error": f"crawler error: {exc!r}"[:300]}

    def run(self) -> None:
        started = now()
        original = self.start
        start_hops = self.resolve_start()
        robots = self.discover()
        if start_hops:
            self.enqueue(original, "seed:start", force=True)
        self.enqueue(self.start, "seed:home", force=True)
        for s in self.args.seed:
            self.enqueue(s, "seed:user", force=True)
        if not self.args.no_probes:
            for pr in self.probes():
                self.enqueue(pr, "seed:probe", force=True)
        budget = max(self.args.max_pages - len(self.seen), 0)
        if len(self.sitemap_urls) > budget:
            self.sitemap_truncated = True
        for u in self.sitemap_urls[:budget]:
            if self.same_site(u):
                self.enqueue(u, "seed:sitemap")
        with open(self.out / "crawl.jsonl", "w", encoding="utf-8") as fh, \
                ThreadPoolExecutor(max_workers=self.args.workers) as pool:
            while True:
                with self.lock:
                    batch, self.queue = self.queue, []
                if not batch:
                    break
                for rec in pool.map(lambda item: self.safe_visit(*item), batch):
                    self.records.append(rec)
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    fh.flush()  # written as we go, so an interrupted crawl keeps what it fetched
                    print(f"{rec.get('status', 'ERR')} {rec['url']}", file=sys.stderr)
        (self.out / "sitemap-urls.json").write_text(json.dumps(self.sitemap_urls, indent=1), encoding="utf-8")
        by_status: dict[str, int] = {}
        for r in self.records:
            k = str(r.get("status", "error"))
            by_status[k] = by_status.get(k, 0) + 1
        meta = {
            "schema_version": SCHEMA_VERSION, "start_url": self.start, "requested_url": original,
            "start_redirects": start_hops, "hosts": sorted(self.hosts),
            "started_utc": started, "finished_utc": now(), "records": len(self.records),
            "by_status": by_status, "robots": robots, "sitemaps": self.sitemaps,
            "sitemap_urls": len(self.sitemap_urls), "sitemap_truncated": self.sitemap_truncated,
            "args": {k: v for k, v in vars(self.args).items() if k != "out"},
        }
        (self.out / "crawl-meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"done: {len(self.records)} records -> {self.out}/crawl.jsonl", file=sys.stderr)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # noqa: D401
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Crawl a site's raw HTML and keep the evidence.")
    ap.add_argument("url", help="start URL, e.g. https://www.example.com/")
    ap.add_argument("--out", default="audit/evidence/crawl")
    ap.add_argument("--host", action="append", default=[], help="extra host to treat as same-site (repeatable)")
    ap.add_argument("--sitemap", action="append", default=[], help="sitemap URL (repeatable); default: robots.txt's")
    ap.add_argument("--seed", action="append", default=[], help="extra URL to fetch (repeatable)")
    ap.add_argument("--skip", action="append", default=[], help="regex of URLs not to fetch (repeatable)")
    ap.add_argument("--max-pages", type=int, default=500)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--delay", type=float, default=0.2, help="seconds each worker waits between requests")
    ap.add_argument("--timeout", type=float, default=20)
    ap.add_argument("--ua", default=DEFAULT_UA)
    ap.add_argument("--accept-language", default="en-US,en;q=0.8")
    ap.add_argument("--no-probes", action="store_true")
    args = ap.parse_args()
    if not urlsplit(args.url).scheme.startswith("http"):
        ap.error("url must start with http:// or https://")
    Crawler(args).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())

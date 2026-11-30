#!/usr/bin/env python3
"""Serve the Quillmoor Kettles fixture site: a small, fictional website with
planted SEO/GEO defects and planted things-that-are-fine.

It exists so the audit scripts and the audit skill can be tested against a
site whose truth is known. The ground truth lives in ``truth.json`` next to
this file; keep the two in sync.

Behaviour that a static file server can't give us is implemented here:
- unknown paths return 200 with the homepage shell (a soft 404);
- ClaudeBot, Claude-SearchBot and PerplexityBot User-Agents get 403 (a WAF-style block),
  even though robots.txt allows them;
- a few known-missing paths return a real 404.

Usage:
    python3 serve.py [--port 8765] [--host 127.0.0.1]

Stdlib only. Binds to 127.0.0.1 by default and prints the base URL once
it is listening.
"""

from __future__ import annotations

import argparse
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent / "site"

# Paths that must 404 for real (everything else unknown soft-404s to the shell).
HARD_404 = {"/llms.txt", "/kettles/discontinued", "/kettles/cascade", "/favicon.ico"}

BLOCKED_UA_TOKENS = ("claudebot", "claude-searchbot", "perplexitybot")

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".xml": "application/xml; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
}

NOT_FOUND = b"<!doctype html><html><head><title>Not found</title></head><body><h1>404</h1></body></html>"
FORBIDDEN = b"<!doctype html><html><head><title>Access denied</title></head><body>Request blocked.</body></html>"


def resolve(path: str) -> Path | None:
    """Map a URL path to a file under site/, or None."""
    if path.endswith("/"):
        path += "index.html"
    candidate = (ROOT / path.lstrip("/")).resolve()
    if ROOT not in candidate.parents and candidate != ROOT:
        return None
    if candidate.is_file():
        return candidate
    html = candidate.with_suffix(".html")
    if html.is_file():
        return html
    index = candidate / "index.html"
    if index.is_file():
        return index
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "nginx/1.24.0"
    sys_version = ""

    def log_message(self, fmt: str, *args: object) -> None:  # keep test output quiet
        if self.server.verbose:  # type: ignore[attr-defined]
            super().log_message(fmt, *args)

    def _send(self, status: int, body: bytes, ctype: str = "text/html; charset=utf-8") -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()

    def do_GET(self) -> None:  # noqa: N802
        ua = (self.headers.get("User-Agent") or "").lower()
        path = urlsplit(self.path).path or "/"
        if any(tok in ua for tok in BLOCKED_UA_TOKENS) and path != "/robots.txt":
            self._send(403, FORBIDDEN)
            return
        if path in HARD_404:
            self._send(404, NOT_FOUND)
            return
        target = resolve(path)
        if target is None:
            # Soft 404: the SPA shell, status 200.
            target = ROOT / "index.html"
        ctype = CONTENT_TYPES.get(target.suffix, "application/octet-stream")
        body = target.read_bytes()
        if target.suffix in (".xml", ".txt"):
            # robots.txt and sitemap.xml need absolute URLs on whatever port we run.
            base = f"http://{self.headers.get('Host') or '127.0.0.1'}"
            body = body.replace(b"{{BASE}}", base.encode())
        self._send(200, body, ctype)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    httpd.verbose = args.verbose  # type: ignore[attr-defined]
    print(f"http://{args.host}:{httpd.server_address[1]}/", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

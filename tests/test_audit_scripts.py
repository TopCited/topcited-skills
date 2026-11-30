"""The full-site-audit scripts, run against the Quillmoor fixture site.

Each planted defect in tests/fixtures/quillmoor/truth.json must be visible in
the evidence the scripts produce, and each thing that is fine must not be
flagged. The committed fixture workspace (used by the eval cases) must match
what the scripts produce today, so script changes can't silently invalidate
the evals.
"""

from __future__ import annotations

import json
import socket
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "quillmoor"
sys.path.insert(0, str(FIXTURE))
import build_workspace  # noqa: E402


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class AuditScriptsOnFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.port = free_port()
        cls.ev = build_workspace.build(Path(cls.tmp.name), cls.port)
        cls.onpage = json.loads((cls.ev / "onpage-summary.json").read_text())
        cls.robots = {b["bot"]: b for b in json.loads((cls.ev / "json" / "robots-check.json").read_text())["bots"]}
        cls.access = json.loads((cls.ev / "json" / "bot-access.json").read_text())["rows"]
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def url(self, path: str) -> str:
        return self.base + path

    # --- planted defects -------------------------------------------------
    def test_gptbot_disallowed_as_training(self) -> None:
        g = self.robots["GPTBot"]
        self.assertFalse(g["homepage_allowed"])
        self.assertEqual(g["group"], "specific")
        self.assertEqual(g["purpose"], "training")

    def test_waf_blocks_claude_and_perplexity(self) -> None:
        refused = {r["bot"] for r in self.access if r.get("status") == 403}
        self.assertEqual(refused, {"ClaudeBot", "Claude-SearchBot", "PerplexityBot"})
        for r in self.access:
            if r["bot"] in refused:
                self.assertTrue(r["differs_from_browser"])

    def test_homepage_empty_shell(self) -> None:
        h = self.onpage["homepage"]
        self.assertEqual(h["words"], 0)
        self.assertTrue(h["app_shell"])
        self.assertEqual(h["h1"], [])
        self.assertEqual(h["internal_links"], 0)
        self.assertIn(self.url("/"), self.onpage["content"]["empty_shell_urls"])

    def test_soft_404(self) -> None:
        self.assertTrue(self.onpage["soft_404"]["detected"])

    def test_noindex_product_in_sitemap(self) -> None:
        self.assertEqual(self.onpage["indexability"]["noindex"], [self.url("/kettles/brook")])
        self.assertEqual(self.onpage["sitemap"]["noindex_in_sitemap"], [self.url("/kettles/brook")])

    def test_sitemap_404_and_broken_link(self) -> None:
        self.assertEqual([x["url"] for x in self.onpage["sitemap"]["not_200"]], [self.url("/kettles/discontinued")])
        broken = {b["url"]: b for b in self.onpage["links"]["broken"]}
        self.assertIn(self.url("/kettles/cascade"), broken)
        self.assertEqual(broken[self.url("/kettles/cascade")]["linked_from"], [self.url("/blog/how-to-descale")])

    def test_preview_build_crawled_from_sitemap(self) -> None:
        recs = [json.loads(l) for l in (self.ev / "crawl" / "crawl.jsonl").read_text().splitlines()]
        prev = next(r for r in recs if r["url"] == self.url("/preview/"))
        self.assertEqual(prev["status"], 200)
        self.assertEqual(prev["found_from"], "seed:sitemap")
        self.assertIn("preview build", prev["title"][0].lower())
        self.assertEqual(prev["robots"], [])

    def test_duplicate_titles(self) -> None:
        dups = self.onpage["titles"]["duplicates"]
        self.assertEqual(len(dups), 1)
        self.assertEqual(set(dups[0]["urls"]), {self.url("/about"), self.url("/faq")})

    def test_identical_rating_markup(self) -> None:
        self.assertEqual(self.onpage["structured_data"]["identical_ratings"],
                         [{"ratingValue": "4.9", "reviewCount": "312", "pages": 2}])

    def test_no_llms_txt(self) -> None:
        self.assertFalse(self.onpage["llms_txt"]["llms.txt"]["real_file"])
        self.assertFalse(self.onpage["llms_txt"]["llms-full.txt"]["real_file"])  # an HTML shell is not a file

    def test_organization_without_sameas(self) -> None:
        orgs = self.onpage["structured_data"]["organizations"]
        self.assertEqual(len(orgs), 1)
        self.assertEqual(orgs[0]["sameAs"], [])

    # --- things that are fine (false-positive traps) ---------------------
    def test_search_bots_allowed(self) -> None:
        for bot in ("Googlebot", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "Claude-SearchBot", "PerplexityBot"):
            self.assertTrue(self.robots[bot]["homepage_allowed"], bot)
            self.assertEqual(self.robots[bot]["pages_blocked"], 0, bot)
        ok = {r["bot"] for r in self.access if r.get("status") == 200 and not r.get("differs_from_browser")}
        self.assertTrue({"Googlebot", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "Claude-User"} <= ok)

    def test_images_all_have_alt(self) -> None:
        self.assertEqual(self.onpage["images"]["missing_alt"], [])
        self.assertGreater(self.onpage["images"]["total"], 0)

    def test_sitemap_present(self) -> None:
        meta = json.loads((self.ev / "crawl" / "crawl-meta.json").read_text())
        self.assertEqual(meta["robots"]["sitemaps"], [self.url("/sitemap.xml")])
        self.assertEqual(self.onpage["sitemap"]["urls"], 9)

    def test_structured_data_parses(self) -> None:
        self.assertEqual(self.onpage["structured_data"]["parse_errors"], [])

    def test_aurora_complete(self) -> None:
        a = self.url("/kettles/aurora")
        self.assertIn(a, self.onpage["indexability"]["canonical"]["self"])
        for k in ("titles", "descriptions", "h1"):
            self.assertNotIn(a, self.onpage[k]["missing"])

    # --- drift guard -----------------------------------------------------
    def test_committed_workspace_matches(self) -> None:
        committed = json.loads((FIXTURE / "workspace" / "audit" / "evidence" / "onpage-summary.json").read_text())
        fresh = json.loads(json.dumps(self.onpage).replace(f":{self.port}/", ":8765/").replace(f":{self.port}\"", ":8765\""))
        for key in ("homepage", "content", "indexability", "titles", "descriptions", "h1", "images",
                    "soft_404", "links", "key_urls", "structured_data", "probes", "llms_txt"):
            self.assertEqual(fresh[key], committed[key],
                             f"{key} differs: re-run tests/fixtures/quillmoor/build_workspace.py and commit")
        drop_ts = lambda s: {k: v for k, v in s.items() if k != "sitemaps"}
        self.assertEqual(drop_ts(fresh["sitemap"]), drop_ts(committed["sitemap"]))


    def test_committed_robots_and_bot_verdicts_match(self) -> None:
        ev = FIXTURE / "workspace" / "audit" / "evidence" / "json"
        committed = {b["bot"]: (b["homepage_allowed"], b["pages_blocked"])
                     for b in json.loads((ev / "robots-check.json").read_text())["bots"]}
        self.assertEqual(committed, {b: (v["homepage_allowed"], v["pages_blocked"]) for b, v in self.robots.items()})
        old = {(r["url"].split(":8765")[-1], r["bot"]): r.get("status")
               for r in json.loads((ev / "bot-access.json").read_text())["rows"]}
        new = {(r["url"].split(f":{self.port}")[-1], r["bot"]): r.get("status") for r in self.access}
        self.assertEqual(old, new)


class CrawlerEdgeCases(unittest.TestCase):
    """Sites that broke earlier versions of the scripts."""

    def serve(self, routes: dict) -> str:
        import http.server
        import threading

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                status, headers, body = routes.get(self.path.split("?")[0], (404, {}, b"nope"))
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v.replace("{PORT}", str(self.server.server_address[1])))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_address[1]}"

    def crawl(self, start: str, *extra: str) -> tuple[Path, list[dict]]:
        import subprocess
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        scripts = ROOT / "skills" / "full-site-audit" / "scripts"
        subprocess.run([sys.executable, str(scripts / "crawl.py"), start, "--out", str(d / "crawl"), "--delay", "0", *extra],
                       check=True, capture_output=True)
        subprocess.run([sys.executable, str(scripts / "onpage.py"), str(d / "crawl")], check=True, capture_output=True)
        subprocess.run([sys.executable, str(scripts / "robots_check.py"), str(d / "crawl")], check=True, capture_output=True)
        recs = [json.loads(l) for l in (d / "crawl" / "crawl.jsonl").read_text().splitlines()]
        return d, recs

    def test_start_redirect_is_followed_and_robots_read(self) -> None:
        html = b"<html><head><title>Home</title><body><h1>Hi</h1><p>Real words here.</p></body></html>"
        base = self.serve({
            "/": (301, {"Location": "/start/"}, b""),
            "/start/": (200, {"Content-Type": "text/html"}, html),
            "/robots.txt": (200, {"Content-Type": "text/plain"}, b"\xef\xbb\xbfUser-agent: *\nDisallow: /\n"),
        })
        d, recs = self.crawl(base + "/")
        meta = json.loads((d / "crawl" / "crawl-meta.json").read_text())
        self.assertEqual(meta["start_url"], base + "/start/")
        home = next(r for r in recs if r["url"] == base + "/start/")
        self.assertGreater(home["word_count"], 0)   # no </head> must not hide the body
        self.assertFalse(home["app_shell"])
        rc = json.loads((d / "json" / "robots-check.json").read_text())
        self.assertFalse(next(b for b in rc["bots"] if b["bot"] == "Googlebot")["homepage_allowed"])  # BOM-safe

    def test_robots_5xx_means_disallow_all(self) -> None:
        base = self.serve({"/": (200, {"Content-Type": "text/html"}, b"<title>x</title><p>words</p>"),
                           "/robots.txt": (503, {}, b"down")})
        d, _ = self.crawl(base + "/")
        rc = json.loads((d / "json" / "robots-check.json").read_text())
        self.assertTrue(rc["robots_unreachable"])
        self.assertFalse(next(b for b in rc["bots"] if b["bot"] == "Bingbot")["homepage_allowed"])

    def test_slash_variants_are_different_urls(self) -> None:
        page = b"<title>A</title><link rel=canonical href='/a'><p>words</p>"
        base = self.serve({"/": (200, {"Content-Type": "text/html"}, b"<title>h</title><a href='/a/'>a</a>"),
                           "/a/": (200, {"Content-Type": "text/html"}, page)})
        d, _ = self.crawl(base + "/", "--no-probes")
        s = json.loads((d / "onpage-summary.json").read_text())
        self.assertIn(base + "/a/", [x["url"] for x in s["indexability"]["canonical"]["other"]])


class RobotsParser(unittest.TestCase):
    def setUp(self) -> None:
        sys.path.insert(0, str(ROOT / "skills" / "full-site-audit" / "scripts"))
        import robots_check
        self.rc = robots_check

    def verdict(self, text: str, bot: str, url: str) -> bool:
        groups = self.rc.parse(text)
        return self.rc.decide(self.rc.rules_for(groups, bot)[1], url)[0]

    def test_specific_group_does_not_inherit_star(self) -> None:
        txt = "User-agent: *\nDisallow: /private/\n\nUser-agent: GPTBot\nDisallow: /blog/\n"
        self.assertTrue(self.verdict(txt, "GPTBot", "https://x.test/private/a"))
        self.assertFalse(self.verdict(txt, "GPTBot", "https://x.test/blog/a"))
        self.assertFalse(self.verdict(txt, "Googlebot", "https://x.test/private/a"))

    def test_multi_agent_group(self) -> None:
        txt = "User-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /\n"
        self.assertFalse(self.verdict(txt, "ClaudeBot", "https://x.test/"))
        self.assertTrue(self.verdict(txt, "Googlebot", "https://x.test/"))

    def test_longest_match_and_allow_wins_tie(self) -> None:
        txt = "User-agent: *\nDisallow: /shop/\nAllow: /shop/kettles\nDisallow: /a\nAllow: /a\n"
        self.assertTrue(self.verdict(txt, "Bingbot", "https://x.test/shop/kettles/aurora"))
        self.assertFalse(self.verdict(txt, "Bingbot", "https://x.test/shop/cart"))
        self.assertTrue(self.verdict(txt, "Bingbot", "https://x.test/a"))

    def test_wildcards_and_anchor(self) -> None:
        txt = "User-agent: *\nDisallow: /*?*\nDisallow: /*.pdf$\n"
        self.assertFalse(self.verdict(txt, "Googlebot", "https://x.test/p?color=red"))
        self.assertFalse(self.verdict(txt, "Googlebot", "https://x.test/a/b.pdf"))
        self.assertTrue(self.verdict(txt, "Googlebot", "https://x.test/a/b.pdf.html"))

    def test_crawl_delay_does_not_split_a_group(self) -> None:
        txt = "User-agent: GPTBot\nCrawl-delay: 5\nUser-agent: CCBot\nDisallow: /\n"
        self.assertFalse(self.verdict(txt, "GPTBot", "https://x.test/"))
        self.assertFalse(self.verdict(txt, "CCBot", "https://x.test/"))

    def test_empty_disallow_allows_all(self) -> None:
        self.assertTrue(self.verdict("User-agent: *\nDisallow:\n", "GPTBot", "https://x.test/"))


if __name__ == "__main__":
    unittest.main()

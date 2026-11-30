# Field notes: traps that cost past audits time

## Fetching
- **WAF or Cloudflare challenges plain fetchers** (403, `cf-mitigated: challenge`, "Just a moment"). Record it as evidence; crawl through a real browser if you must, and say so. Don't follow Cloudflare `/cdn-cgi/` links (decoy "labyrinth" pages).
- **Rate limits**: hosted stores (Shopify) return 429 after roughly 70 fast requests from one IP. Lower `--workers`, raise `--delay`, sample, use `/products.json`, and state what was sampled.
- **Transient 5xx**: re-run the crawl for those URLs before reporting them.
- **Non-UTF-8 sites** (GBK/GB2312, Shift-JIS): the crawler sniffs `<meta charset>`; keep the raw bytes for robots.txt and llms.txt too, since servers often omit the charset.
- **HTTP-only sites**: Chrome's HTTPS-first mode blocks them for real users, but Playwright disables it by default, so automated renders look fine. Lighthouse needs `--chrome-flags="--disable-features=HttpsUpgrades"`.

## Site behaviour
- **SPA shells** answer every path, including `/robots.txt` and `/llms.txt`, with the same 200 page. Identical byte sizes across paths are the tell.
- **Cookie-only languages**: crawlers send no cookies, so they only ever see one language. Switch in a browser, then refetch the URL with that cookie.
- **Animated headings** split into one span per letter read as "Y o u r  F i n a n c e" to text extraction.
- **Per-UA or per-referrer differences** can mean a compromised server (spam injected for search bots, redirects for mobile users). Treat it as an incident; never run or commit a payload.

## Measurement
- **A run marked "success" can still be unusable**: cut off mid-sentence, a status line ("Comparing options"), a sign-in or cookie wall, a bot check. Read every answer.
- **Search collectors can return results for the wrong query** (one word of it, or junk). Reproduce in a browser before reporting; drop an engine whose results are off-topic, and say you dropped it.
- **Brand-name matching**: a long brand name misses short mentions ("Acme AI" vs "Acme"); a short competitor name can match common words or news sources. Check matches in context.
- **Name collisions** change everything: always put the domain in branded prompts ("Acme (acme.com)").

## Packaging
- Write CommonMark-clean Markdown: a blank line before every list and table, 2-space nesting is not enough for some renderers (use 3–4 spaces). Render with a CommonMark library (markdown-it) if you publish HTML.
- When `crawl.jsonl` is too big to commit, commit `crawl.jsonl.gz`; the scripts read either. Cite the `evidence/crawl/` folder, not the file.
- Facts go stale fast (competitors get acquired, prices change): date every number, and re-verify competitors before head-to-heads.

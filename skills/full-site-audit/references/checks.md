# Check catalog

Every check an audit runs: how, what evidence file it leaves, and the check ID
a finding uses in `findings.json` (IDs live in `scripts/checks.json`; add new
ones, never rename). **U** = run on every audit. **S** = run when the trigger
appears in the evidence.

## Universal checks

### Crawl and on-page — U
`crawl.py` → `onpage.py`. Seed from robots.txt's sitemaps and every same-site
link; include every host in scope (`--host shop.example.com`). Read
`onpage-summary.txt` top to bottom; every line is a candidate finding or a
"what's fine" item.

| What to look for | Check ID |
|---|---|
| Pages with 0 words in raw HTML (homepage especially) | `empty-shell` |
| A should-404 probe returning 200 | `soft-404` |
| `noindex` on a page buyers need (product, pricing, guides) | `noindex-important-page` |
| No sitemap, or robots.txt names one that 404s | `sitemap-missing` |
| Sitemap URLs that 404, redirect or are noindex | `sitemap-broken-urls` |
| Internal links to 4xx/5xx | `broken-internal-links` |
| Links to redirects, chains, 302/307 for permanent moves | `redirect-problems` |
| www/bare, http/https, slash, case variants all 200 | `duplicate-host-variants` |
| Preview, staging, A/B or test builds reachable (sitemap, links, probes) | `test-build-public` |
| App, account, cart or search-result routes without noindex | `app-routes-indexable` |
| Canonical missing, empty, multiple, or pointing elsewhere | `canonical-problems` |
| Shared titles | `duplicate-titles` |
| Missing titles or meta descriptions | `missing-titles-or-descriptions` |
| No H1, several H1s, per-letter animated headings | `heading-problems` |
| Images without alt | `images-missing-alt` |

Probe extra paths when the site suggests them: `/staging/`, `/preview/`,
`/test/`, `/ab-test/`, `/beta/`, `/app/`, `/admin/`, `/wp-admin/`, `/login`,
and a nonexistent child under each content type. Pass them with `--seed`.

### Crawler access — U
`robots_check.py` (what robots.txt says, per bot) and `bot_access.py` (what
the server does, per bot UA) on the homepage plus 2–3 `key_urls`.

| What to look for | Check ID |
|---|---|
| A **search/answer** bot disallowed | `robots-blocks-search-bot` |
| A **training** bot disallowed: a policy choice; present it as one | `robots-blocks-training-bot` |
| Disallow rules hiding buyer-question pages (e.g. `Disallow: /*?*`) | `robots-blocks-pages` |
| A bot UA gets 403, a challenge, a different title or a very different size | `waf-blocks-bot` |

A group naming a bot does **not** inherit `User-agent: *` rules
(`star_rules_not_inherited` in the JSON). Cloudflare and other CDNs can block
AI bots by default; robots.txt may allow what the edge refuses.

### Rendering vs raw HTML — U
Render the homepage and 3–5 key templates in a real browser (Playwright,
desktop 1440×900 and mobile 390×844) and compare rendered text length with
the crawl's `word_count`. Save screenshots and `screenshots/rendered.json`
(title, rendered text length, console errors, failed requests). A big gap
confirms `empty-shell`; no gap and 0 words means the page is really empty.

**No browser** (a hosted agent, CI, a locked-down machine): TopCited's URL
analysis renders the page in its own browser and compares it with the raw
HTML (see the `topcited-api` skill, URL analysis; these endpoints are not in
the public API spec, so they may change). It costs 1 T-coin per URL, so say so
first and keep to the homepage and 3–5 key templates. Each analysis is also
saved to the account's Site Audit history under its active brand; tell the
requester when the site isn't theirs.

```bash
topcited api -X POST seo/analyze -d '{"url": "https://www.example.com/pricing"}'   # note analysis_id
# poll every 12 s for up to ~2 minutes; still pending? run the loop again
for i in $(seq 8); do
  topcited api seo/analyses/<analysis_id> > audit/evidence/render/<page>.json
  python3 -c 'import json,sys; sys.exit(json.load(open(sys.argv[1]))["ai_visibility"]["status"] == "pending")' \
    audit/evidence/render/<page>.json && break
  sleep 12
done
```

If the POST times out, the T-coin may already be spent: look for the analysis
with `topcited api seo/analyses -f url=<url>` before posting again. Give up
after about 5 minutes of `pending`. On `error`, retry once with
`topcited api -X POST seo/analyses/<analysis_id>/ai-visibility` (free, though a
hosted agent may still ask the user to approve it), then stop: rendering is
*not run* for that page, with the error as the reason. Read:

- `ai_visibility.verdict`: `verdict` and `hidden_pct`. `blocked` means the
  renderer couldn't load the page, so rendering is *not run* for it, not a
  finding;
- `ai_visibility.signal_visibility`, one state per signal (`title`,
  `meta_description`, `canonical`, `author`, `json_ld`, `h1`, `headings`,
  `words`, `internal_links`, `images`); `null` on a finished analysis means the
  render couldn't be measured (*not run*). `visible` means the raw HTML has it
  and `missing` means neither view does. Any other state (`hidden`,
  `placeholder`, `understated`) means the browser shows something the raw HTML
  lacks, or materially more of it; which of the three follows TopCited's
  scoring, not the size of the gap. The counts (`words`, `headings`,
  `internal_links`, `images`) stay `visible` unless the gap is material: for
  `words`, at least 150 more words and twice as many.

`empty-shell` is confirmed when the crawl's `word_count` for the page is 0 (or
close) and either `words` is not `visible` or the verdict is `not_visible`. A
page whose raw HTML has real text and whose `words` is not `visible` is partly
JavaScript-loaded: report that, not an empty shell. Call a page really empty
only when the raw HTML has no words, `words` is `visible` and the verdict is
`visible`.

This route has no screenshots, so "How this was verified" names TopCited's
renderer instead. No TopCited account either: rendering is *not run*
(`findings.json → not_run`).

### Standard files — U
Fetch and save to `wellknown/`: `robots.txt`, `llms.txt`, `llms-full.txt`,
`sitemap.xml`, `/.well-known/security.txt`, `/.well-known/ai-catalog.json`,
`/.well-known/agent-card.json`, `/.well-known/mcp.json`, `manifest.webmanifest`,
`feed.xml`/`rss.xml`, `index.md`. Record status, content type and size; the
same size on every path means an app shell answers everything.

| What to look for | Check ID |
|---|---|
| No `/llms.txt`, or an HTML page served there | `llms-txt-missing` |
| llms.txt that dumps links, describes the wrong thing, is over ~1 MB, or links dead pages | `llms-txt-weak` |

### Hosting, TLS, headers — U
Into one file, `agent-and-offsite-checks.txt`: `dig` A/AAAA/CNAME/MX/TXT/NS/CAA
and `_dmarc`; RDAP registration date (`curl https://rdap.org/domain/<domain>`);
`openssl s_client -servername <host> -connect <host>:443` (issuer, notAfter,
SAN); response headers for `/`, the bare host and `http://`; whether HTML,
JS and CSS are compressed (`curl -sI -H 'Accept-Encoding: gzip, br'`); cache
headers on static assets; HTTP/2.

| What to look for | Check ID |
|---|---|
| No HTTPS, certificate expiring within ~30 days, mixed content, no HSTS | `tls-or-https-problems` |
| Missing security headers, exposed admin, DMARC missing or `p=none` | `security-hygiene` |
| Uncompressed JS/CSS, multi-MB images, eager chat/video SDKs | `uncompressed-or-heavy-assets` |

### Lab performance — U
Lighthouse, mobile preset, pinned version, 2–5 pages (home, a product or
pricing page, a content page, the heaviest template):
`npx lighthouse@12.2.1 <url> --form-factor=mobile --output=json --output-path=audit/evidence/lighthouse/<page>-mobile.json --chrome-flags="--headless=new"`.
Report Performance, FCP, LCP, TBT, CLS and name the cause from the JSON.
Lab numbers are relative; say there is no field data unless you have it.
Check ID: `slow-pages`.

**No browser:** the PageSpeed Insights API runs Lighthouse on Google's servers.
It needs a Google API key with the PageSpeed Insights API enabled (free, from
the Google Cloud console); calls without one are refused (HTTP 429, a daily
quota of 0, checked 2026-12-16).

```bash
curl -s "https://www.googleapis.com/pagespeedonline/v5/runPagespeed?url=<url-encoded>&strategy=mobile&category=performance&key=$PAGESPEED_API_KEY" \
  -o audit/evidence/lighthouse/<page>-mobile-psi.json
```

The key goes in the environment (`PAGESPEED_API_KEY`), never in a chat message
or an evidence file, and is restricted to the PageSpeed Insights API: an agent
can read anything in its environment.

A response without `lighthouseResult` is an error (quota, bad key, unreachable
page): keep its `error.message` as the reason and record the page as *not run*;
don't cite the file as a measurement. Otherwise report
`lighthouseResult.lighthouseVersion` (Google's, not one you pinned), the
performance score and FCP, LCP, TBT and CLS from `lighthouseResult.audits`.
`loadingExperience` and `originLoadingExperience` carry real-user Chrome UX
Report data when the site has enough traffic: report those as field data,
which a local run never has. No key and no browser: lab performance is
*not run*.

### Structured data and on-site entity — U
From the crawl's JSON-LD (`onpage-summary.json → structured_data`).

| What to look for | Check ID |
|---|---|
| JSON-LD parse errors, wrong types, FAQ markup that doesn't match visible text | `structured-data-errors` |
| `aggregateRating` with no visible reviews; identical ratings on many products | `unsupported-rating-markup` |
| No Organization entity, or one without `sameAs`, logo, legal name, contact | `organization-schema-incomplete` |

### Content, facts and claims — U
Read the key pages. Compare every fact that appears twice (prices, specs,
product names, plan limits, founding year, addresses) across pages, the
preview build, schema and third-party listings.

| What to look for | Check ID |
|---|---|
| The same fact stated differently | `inconsistent-facts` |
| "No. 1", awards, certifications, user counts with no evidence page | `unverified-claims` |
| Advice, finance, health or safety content with no named, qualified author | `thin-authorship` |
| Testimonials or "customer stories" that look staff-written | `testimonial-authenticity` |

### Off-site entity and trust — U
Search the bare brand, brand + category, the domain, and the legal name (a
real browser, signed out; save screenshots or result lists under
`visibility/serp/`).

No browser: when the audited site is the account's active brand (`topcited
brand show`), TopCited's Google/Bing monitoring can run these searches. The
public API can't delete a query set, so the set stays in the account and its
keywords join the brand's monitoring totals: say so, and reuse the set if
`topcited monitor sets list` already has one. Create it with `--manual`, or it
runs, and charges, every day:

```bash
topcited monitor sets create "<Brand> brand searches" -p google -p bing \
  --type search_keyword --manual -q "<brand>" -q "<brand> <category>" -q "<domain>"
topcited monitor run "<Brand> brand searches" --dry-run
topcited monitor run "<Brand> brand searches" --wait --yes
```

The dry run's `estimate_tcoins` is the cost of the run; say it before the real
run.

The public API returns no result lists. Per keyword it gives the brand's rank
and mention rate (`topcited api monitoring/metrics/per-query -f query_set_id=<set id>`)
and, where the brand was absent, which tracked competitors appeared
(`topcited api monitoring/gaps -f query_set_id=<set id>`). Report those as
TopCited-computed, keep them out of `answers.jsonl` (a search line there needs
its `results`), and support `search-results-owned-by-others` only through
tracked competitors; who else owns the results is *not run*. For any other
site the numbers would be about the wrong brand: brand searches are *not run*.
A web-search tool is fine for finding reviews, press and listings, but its
order is not a search engine's ranking, so never report a rank from it.

Look for review platforms (Trustpilot, Google, G2, App
Store), press, directories, Reddit/forums, and official social profiles.

| What to look for | Check ID |
|---|---|
| Other companies, words or look-alike products own the name | `brand-name-ambiguity` |
| Few or no independent reviews, press or community mentions | `no-independent-footprint` |
| Directories, app stores, registries or marketplaces contradicting the site | `third-party-listing-conflict` |
| Profiles that exist but aren't linked from the site or in `sameAs` | `social-profiles-unlinked` |
| Brand or category searches owned by other sites | `search-results-owned-by-others` |

### AI-visibility baseline — U
Follow the `ai-visibility-baseline` skill. Findings that come from it:
`not-named-in-ai-answers`, `ai-answers-advise-caution`,
`ai-answers-wrong-facts`, `competitors-win-head-to-head`. When it was not
run, add `{"check": "ai-visibility-baseline", "reason": "..."}` to
`findings.json → not_run`.

## Situational checks

| Trigger in the evidence | Check | Check ID |
|---|---|---|
| Raw HTML is an empty `<div id="app">`/`#root`, same size on every path | Rendered crawl of the site; check whether product cards are real `<a href>` links | `empty-shell` |
| `hreflang`, a language switcher, or `/en/`, `/zh/` paths | Fetch every alternate; check return links, `lang` attributes, translated brand name; switch language in a browser and refetch with the cookie (cookie-only i18n is invisible to crawlers) | `hreflang-problems` |
| A bot UA gets different bytes from Chrome, unknown URLs behave differently on mobile, or an end-of-life server | UA × referrer × path matrix (`bot_access.py` per URL), body hashes; trace any redirect in a throw-away browser; **never execute or commit a payload** (hash it) | `server-compromise-or-cloaking` |
| Site is HTTP only | Chrome's HTTPS-first mode blocks it for users; Playwright disables that by default, so automated renders won't show it; run Lighthouse with `--chrome-flags="--disable-features=HttpsUpgrades"` and say so | `tls-or-https-problems` |
| Catalogue in a regulated category (chemicals, supplements, weapons parts, finance) | Screen listings against the relevant public lists; frame as "for your compliance review, not a legal opinion" | `compliance-sensitive-content` |
| Developer tool, API or AI-agent product | npm/PyPI listing, GitHub repo public?, MCP registry entries, agent cards, `Accept: text/markdown` twins, dead links in agent docs | `third-party-listing-conflict`, `inconsistent-facts` |
| Mobile app or browser extension | App Store / Play / Chrome Web Store listing: name, publisher, claims vs site; look-alike apps | `third-party-listing-conflict`, `brand-name-ambiguity` |
| Gallery of customer stories, reviews or case studies | Who is credited, first-person claims, how many are staff | `testimonial-authenticity` |
| Programmatic page families (one page per year, city, model) | Words per template after removing shared boilerplate; facts in sentences vs only in tables | `inconsistent-facts`, `thin-authorship`, `other` |
| Hosted store (Shopify etc.) | Sample slowly (rate limits), use `/products.json` for the catalogue, say what was sampled | — |
| Spec sheet or brochure from the owner | Cross-check every number; report conflicts for the owner to resolve | `inconsistent-facts` |

Anything else: `other`, with what it is in the title.

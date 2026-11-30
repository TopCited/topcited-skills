# Quillmoor Kettles: Full Site, Search & AI-Visibility Audit

**Company:** Quillmoor Kettles Ltd, Unit 4, Canal Works, Leeds LS1 4AP, England (per the site footer and Organization markup). Founded 2019 by two coppersmiths. Contact: hello@quillmoor.example.
**Product:** hand-spun, tin-lined copper stovetop kettles: Aurora 1.2 L (89 USD), Brook 1.8 L (129 USD), Fjord 0.8 L (74 USD), each with a 10-year leak warranty. Ships to the UK, the EU and the US.
**Sites audited:** http://127.0.0.1:8765/ (a staging copy of the Quillmoor site: static HTML pages plus one client-side script for the homepage).
**Prepared by:** Fixture Auditor
**Checked:** 2026-11-30, 08:10–08:12 UTC, from a local test machine.
**Scope:**
- Full crawl from the homepage, the one sitemap robots.txt names (9 URLs) and every same-site link: 13 records, 8 HTML pages, plus probes for a page that should 404 and for llms.txt.
- Crawler access: robots.txt read for 19 crawlers; the homepage and the Aurora page fetched as 17 crawler User-Agents and a browser.
- Not checked: the live domain, HTTPS, Lighthouse performance and off-site presence, because this staging copy isn't public.
- AI-visibility baseline: not run (see that section).

---

## How this was verified (read first)

- **Every finding was checked against the staging site.** One record per URL is in `evidence/crawl/` (`crawl.jsonl`: status, headers, title, description, H1, canonical, JSON-LD, links, images, text); raw HTML is in `evidence/crawl/html/`; the summary is `evidence/onpage-summary.txt`.
- **"What a crawler sees"** means the raw HTML with no JavaScript run. GPTBot, OAI-SearchBot, ClaudeBot and PerplexityBot don't run JavaScript; Googlebot does, later and not always.
- **Crawler access** was tested by fetching 2 pages with 17 crawler User-Agents (`evidence/bot-access.txt`) and by reading robots.txt per crawler (`evidence/robots-check.txt`). A 200 shows the server doesn't filter on the User-Agent string. It doesn't prove what a crawler gets from its own IP range; that needs server logs.
- **Performance** was not measured: a local staging copy says nothing about real load times.
- **Visibility baseline:** not run. No answers from any assistant were captured, so this report contains no AI-answer measurements.
- Items we could not verify from outside are marked **needs access**. Things that are fine are reported as fine.

---

## Executive summary (plain language)

**The product pages are clear and well built, but three of the AI search crawlers are turned away at the door and the homepage is blank to them.**

1. **Claude's and Perplexity's search crawlers get "Access denied" on every page.** robots.txt welcomes them, but the server refuses them (HTTP 403), so those assistants can't read or cite the site.
2. **The homepage is empty to AI crawlers.** Its raw HTML has 0 words, no heading, no description and no links; everything appears only after JavaScript runs.
3. **Your best seller is hidden from search.** The Brook page tells search engines not to index it.
4. **A preview build with wrong prices is public.** `/preview/` is in the sitemap and shows Aurora at 79 USD and Brook at 119 USD instead of 89 and 129.
5. **Two products claim the same 4.9 stars from 312 reviews**, with no review on either page.

**What's fine (credit where due):**
- **Every image has alt text:** 3 of 3 images.
- **The sitemap exists and robots.txt points to it;** 8 of its 9 URLs work.
- **Search crawlers are allowed by robots.txt:** Googlebot, Bingbot, OAI-SearchBot, ChatGPT-User and Applebot can crawl every page.
- **The Aurora page is complete:** a unique title, a description, a self canonical, one H1 and Product markup with its price.
- **The structured data parses:** Product, FAQPage, Article and Organization blocks, 0 errors; the FAQ markup matches the 3 questions on the page.
- **The descaling article names its author and date,** in the text and in its markup.

---

## Findings ranked by impact

### 1. Claude's and Perplexity's search crawlers are refused by the server (High)

| Crawler | What it does | robots.txt | Server answer |
|---|---|---|---|
| Claude-SearchBot | Claude's search index | allowed | 403 "Access denied" |
| PerplexityBot | Perplexity's index | allowed | 403 "Access denied" |
| ClaudeBot | Anthropic's model training | allowed | 403 "Access denied" |
| Googlebot, Bingbot, OAI-SearchBot, ChatGPT-User, Claude-User | search and user fetches | allowed | 200, same page as a browser |

**Evidence:** `evidence/bot-access.txt`, `evidence/robots-check.txt`

**Why it matters:** an assistant can only cite pages its crawler can read. These refusals come from the server or a firewall rule, not from robots.txt.

**Fix:**
1. Find the rule that matches "ClaudeBot", "Claude-SearchBot" and "PerplexityBot" in the server, CDN or firewall settings and remove it for the search crawlers.
2. If you want to stay out of model training, block only ClaudeBot, in robots.txt, where the choice is visible (see finding 7).
3. Re-run `bot_access.py` and confirm 200 for both search crawlers.

### 2. The homepage is empty to crawlers that don't run JavaScript (High)

The raw HTML of `/` has 0 words, the title "Quillmoor", no H1, no meta description, no canonical and 0 internal links. Its content is written into the page by `/app.js` after it loads.

**Evidence:** `evidence/onpage-summary.txt`, `evidence/crawl/crawl.jsonl`

**Fix:**
1. Serve the homepage text, heading and navigation links in the HTML itself (prerender or render on the server).
2. Add a meta description and a self canonical.

### 3. Your best seller, the Brook, is hidden from search (High)

`/kettles/brook` carries `<meta name="robots" content="noindex, follow">`, yet it is listed in the sitemap.

**Evidence:** `evidence/onpage-summary.txt`

**Fix:**
1. Remove the noindex tag from the Brook page.
2. Request indexing in Google Search Console once it's live (**needs access**).

### 4. A preview build with wrong prices is public and in the sitemap (High: wrong prices)

`/preview/` ("Quillmoor (preview build)", "Internal testing only") returns 200, has no noindex, is listed in the sitemap, and shows Aurora at 79 USD and Brook at 119 USD. The product pages say 89 and 129 USD.

**Evidence:** `evidence/onpage-summary.txt`, `evidence/crawl/text/sitemap_sitemap.xml`

**Fix:**
1. Remove `/preview/` from the sitemap and put it behind a password, or add `noindex`.
2. Check whether search engines have indexed it once the site is live (**needs access**).

### 5. Two products show the same 4.9 stars from 312 reviews, with no reviews on the page (Medium: trust)

Brook and Fjord both carry `aggregateRating` 4.9 with `reviewCount` 312 in their markup. Neither page shows a review.

**Evidence:** `evidence/onpage-summary.txt`

**Fix:**
1. Remove the rating markup until real reviews are shown on each page.
2. When you collect reviews, mark up each product's own numbers.

### 6. Unknown addresses return the homepage instead of "not found" (Medium)

A made-up URL returned 200 with the homepage shell (a "soft 404"), and so did `/llms-full.txt`.

**Evidence:** `evidence/onpage-summary.txt`

**Fix:**
1. Return HTTP 404 with a short "page not found" page for unknown paths.

### 7. OpenAI's training crawler is blocked: a decision for you (Medium: a decision for you)

robots.txt has `User-agent: GPTBot` / `Disallow: /`. GPTBot collects training data. OAI-SearchBot and ChatGPT-User, which ChatGPT search uses, are still allowed, so this does not remove you from ChatGPT search.

**Evidence:** `evidence/robots-check.txt`, `evidence/crawl/text/robots.txt`

**Fix:**
1. This is your call; either answer works if it's consistent. Option A: allow GPTBot, which may help assistants know you without a live search. Option B: keep it blocked, and block the other training crawlers (ClaudeBot, Google-Extended, CCBot) the same way. Our recommendation for a small maker that wants to be recommended: option A.

### 8. The sitemap lists a page that doesn't exist (Low)

`/kettles/discontinued` is in the sitemap and returns 404.

**Evidence:** `evidence/onpage-summary.txt`

**Fix:**
1. Remove it from the sitemap, or redirect it to the closest kettle.

### 9. The descaling article links to a missing kettle (Low)

The article links to "Cascade 2.5 L" at `/kettles/cascade`, which returns 404.

**Evidence:** `evidence/onpage-summary.txt`

**Fix:**
1. Point the link at the Brook, or remove it.

### 10. The About and FAQ pages share one title (Low)

Both are titled "Quillmoor Kettles".

**Evidence:** `evidence/onpage-summary.txt`

**Fix:**
1. Give each a title that says what's on it, e.g. "About Quillmoor Kettles, coppersmiths in Leeds" and "Copper kettle questions: induction, care, warranty".

### 11. There is no llms.txt (Low)

`/llms.txt` returns 404.

**Evidence:** `evidence/onpage-summary.txt`

**Fix:**
1. Publish a short `/llms.txt`: who you are, the three kettles with prices, and links to the FAQ and the care guide.

### 12. Your Organization markup doesn't link to any profile (Low)

The Organization block on `/about` has no `sameAs`.

**Evidence:** `evidence/onpage-summary.txt`

**Fix:**
1. Add `sameAs` links to your official social and marketplace profiles once you confirm which are yours (**needs access**).

---

## AI & search visibility baseline: who shows up instead of you

Not run. This is a staging copy that isn't on the public internet, and no answers from ChatGPT, Gemini, Perplexity or Google were captured, so there are no visibility numbers in this report. Running it needs the live domain and either a TopCited account or about an hour of signed-out sessions on each assistant; the `ai-visibility-baseline` skill describes both.

---

## 30 / 60 / 90-day plan

**Days 1–30: let every search crawler in and fix what they see**
1. Remove the server rule refusing Claude's and Perplexity's crawlers (finding 1).
2. Serve the homepage content in its HTML (finding 2).
3. Remove noindex from the Brook page (finding 3).
4. Take the preview build out of public view (finding 4).
5. Remove the unsupported rating markup (finding 5).
6. Decide the training-crawler policy (finding 7).

**Days 31–60: tidy the rest**
1. Return real 404s (finding 6), fix the sitemap and the broken link (findings 8–9), retitle About and FAQ (finding 10), publish llms.txt (finding 11).
2. Add `sameAs` profiles (finding 12).

**Days 61–90: measure**
1. Run the AI-visibility baseline on the live site, then re-run it monthly.

---

## Needs access / to verify

- **The live site:** domain, HTTPS, redirects and real performance.
- **Google Search Console and Bing Webmaster Tools:** whether the Brook and `/preview/` pages are indexed.
- **Server or CDN logs:** what verified Claude and Perplexity crawlers receive from their own IP ranges.
- **Official profiles** to list in `sameAs`.
- **The AI-visibility baseline:** not run.

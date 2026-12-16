<!-- Template. Replace every [bracketed instruction] and delete the ones that don't apply.
     Then run: python3 <skill>/scripts/lint_report.py audit/YYYY-MM-DD-full-site-audit.md -->
# [Brand]: Full Site, Search & AI-Visibility Audit

**Company:** [legal operator, address, contact; founder if public]
**Product:** [what it sells, how to buy it, prices with units]
**Sites audited:** [https://www.example.com/ (stack, hosting in a few words); every other host in scope]
**Prepared by:** [auditor]
**Checked:** [YYYY-MM-DD, HH:MM–HH:MM UTC, from where]
**Scope:**
- [Crawl: N HTML pages from the homepage, N sitemap URLs and every same-site link; probes for 404s, test builds and llms.txt]
- [What was only sampled, and why]
- [Live checks run: crawler access, rendering (browser, or TopCited's renderer), DNS/TLS/headers, Lighthouse (local, or PageSpeed Insights)]
- [Baseline: N prompts on [engines] and N searches, or "not run" and why]

---

## How this was verified (read first)

- **Every finding was checked against the live site.** One record per URL is in `evidence/crawl/` (`crawl.jsonl`: status, headers, title, description, H1, canonical, JSON-LD, links, images, text); raw HTML is in `evidence/crawl/html/`; the summary is `evidence/onpage-summary.txt`.
- **"What a crawler sees"** means the raw HTML with no JavaScript run. GPTBot, OAI-SearchBot, ClaudeBot and PerplexityBot don't run JavaScript; Googlebot does, later and not always.
- **Crawler access** was tested by fetching [N] pages with [N] bot User-Agents (`evidence/bot-access.txt`) and by reading robots.txt per bot (`evidence/robots-check.txt`). A 200 shows the server doesn't filter on the User-Agent string. It doesn't prove what a crawler gets from its own IP range; that needs server logs.
- **Performance** figures are lab-only Lighthouse mobile runs in `evidence/lighthouse/`, with no real-user data. Read them as relative. [Through PageSpeed Insights instead: say so, give Google's Lighthouse version, and report its real-user data where it has any.]
- **Visibility baseline:** [how answers were collected, when, on which engines; every answer was read by hand; what was excluded and why — or "not run" and why].
- Items we could not verify from outside are marked **needs access**. Things that are fine are reported as fine.

---

## Executive summary (plain language)

**[One bold sentence: the verdict.]**

1. **[Most important point, in plain words.]**
   - [A number with its denominator.]
   - [A verbatim AI quote, if you have one.]
2. **[Next point.]**

**What's fine (credit where due):**
- **[What works]:** [with numbers].

---

## Findings ranked by impact

### 1. [What's wrong, in plain words] ([Critical|High|Medium|Low])

[What you saw: a table, exact counts, quoted text.]

**Evidence:** `evidence/[file]`

**Fix:**
1. [A concrete step.]

---

## AI & search visibility baseline: who shows up instead of you

[Follow the ai-visibility-baseline skill: What was asked / What we could use / Non-branded / Branded / Head-to-heads / Google. Counts as "N of M usable".]
[If not run: "Not run: [why]. Running it needs [what]." and list it under Needs access.]

---

## 30 / 60 / 90-day plan

**Days 1–30: [fix what crawlers see, and decide the open questions]**
1. [Step] (finding N).

**Days 31–60: [answer the questions you lose today]**
1. [Step] (finding N).

**Days 61–90: [earn the mentions assistants cite]**
1. [Step]. Re-run the baseline monthly.

---

## Needs access / to verify

- **Google Search Console and Bing Webmaster Tools:** [index coverage, brand-query impressions, Core Web Vitals field data].
- **Server or CDN logs:** whether verified search and AI crawlers fetch the pages, and what they get.
- **[Facts only the owner can confirm.]**

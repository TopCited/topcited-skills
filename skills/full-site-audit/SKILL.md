---
name: full-site-audit
description: Use when asked for a full site audit, website audit, SEO/GEO audit or AI-visibility audit of a company's website that ends in a written report for its owner, a customer or a prospect — crawling the whole site, checking what search and AI crawlers can read, entity and trust signals, and what ChatGPT, Gemini, Perplexity or Google say about the brand. Also when re-running, extending or reviewing such an audit. Not for a quick one-page check or fixing a single known issue.
---

# Full site audit

An evidence-backed audit of one website: what stops search engines and AI
assistants from **finding**, **citing** and **trusting** the brand, ranked by
impact, with a 30/60/90-day plan. Every claim in the report points at a file
in the evidence folder, so anyone can re-check it.

## The rules (each one exists because an audit got it wrong)

1. **Evidence or it isn't a finding.** Every finding names a file under
   `evidence/` (or a URL you fetched) that shows it. No evidence → it goes in
   "Needs access / to verify".
2. **Never invent measurements.** If the AI-visibility baseline was not run,
   the report says *not run* and why. Never estimate what assistants
   "probably" say, and never quote an answer you didn't capture.
3. **Judge crawler visibility from raw HTML.** GPTBot, OAI-SearchBot,
   ClaudeBot and PerplexityBot don't run JavaScript. A browser render shows
   what people see, not what AI crawlers see.
4. **A User-Agent test is not proof.** A 200 for a spoofed bot UA shows the
   server doesn't filter on the UA string; it doesn't show what the real bot
   gets from its own IP range. Write that caveat in the report.
5. **Training bots are a policy choice, search bots are visibility.**
   Blocking GPTBot or ClaudeBot keeps content out of training; blocking
   OAI-SearchBot, Claude-SearchBot or PerplexityBot removes the site from
   those assistants' answers. Never conflate them.
6. **Report what's fine.** Credit what works, with numbers, so nobody
   "fixes" it.
7. **Honest denominators.** "Named in 3 of 20 usable answers", with what was
   excluded and why. Measurement-tool failures are disclosed, never hidden.
8. **The owner's decisions stay theirs.** Compliance listings, spec
   conflicts, ownership or data-source disclosure, training-bot policy,
   address presentation: give options and a recommendation, don't decide.
9. **Lint before you deliver** (`scripts/lint_report.py`). A report that
   fails the contract isn't done.

## Workflow

Scripts are Python 3.9+ stdlib (no installs). Run them from the audit
workspace root; `S` is this skill's `scripts/` folder.

1. **Workspace.** Create `audit/evidence/` and copy
   [templates/README.md](templates/README.md) and
   [templates/gitignore](templates/gitignore) (as `.gitignore`). Note the
   start time in UTC and where you're checking from (e.g. "a US datacenter",
   "a home connection in Leeds").
2. **Intake.** From the site itself: legal operator, address, what it sells
   and at what price, every host in scope (shop, app, docs, other language
   sites), target markets and languages. Ask the requester only what the
   site can't tell you.
3. **Start the AI-visibility baseline early**, because answers take time to
   collect: follow the `ai-visibility-baseline` skill
   ([../ai-visibility-baseline/SKILL.md](../ai-visibility-baseline/SKILL.md)).
   If it can't run (no account, no answers captured), carry on and mark it
   *not run* — rule 2.
4. **Crawl and summarize** (universal):
   ```bash
   python3 $S/crawl.py https://www.example.com/ --out audit/evidence/crawl   # --host for each extra host (shop, docs)
   python3 $S/onpage.py audit/evidence/crawl --out audit/evidence
   python3 $S/robots_check.py audit/evidence/crawl --out audit/evidence
   python3 $S/bot_access.py <key_urls from onpage-summary.json> --out audit/evidence
   ```
5. **Universal checks the scripts don't do** — rendering vs raw HTML,
   standard files, DNS/TLS/headers/compression, lab performance, on-site
   entity, off-site entity and trust, brand searches. How, and the evidence
   file each produces: [references/checks.md](references/checks.md). No
   browser where you run (a hosted agent, CI)? Rendering, lab performance and
   brand searches have a no-browser route there; any other browser step
   (a rendered crawl, switching languages) is *not run*. Never drop a check
   silently.
6. **Situational checks** when their trigger shows up in the evidence (SPA
   shell, multi-language, per-UA differences, regulated catalogue, agent or
   developer product, app product, reviews gallery …): same file, trigger
   table.
7. **Decide findings.** Read the evidence, not your memory. Rank by how
   directly each issue stops the brand being found, cited or trusted on the
   baseline's buyer questions; use the severity rubric in
   [references/report-contract.md](references/report-contract.md). Give
   every finding a check ID from [scripts/checks.json](scripts/checks.json).
   For SEO/GEO judgment calls, consult the `seo-geo` skill
   ([../seo-geo/SKILL.md](../seo-geo/SKILL.md)).
8. **Write** `audit/YYYY-MM-DD-full-site-audit.md` from
   [templates/report.md](templates/report.md), and
   `audit/YYYY-MM-DD-findings.json` (same findings, machine-readable; format
   in the report contract).
9. **Lint and fix until clean:**
   ```bash
   python3 $S/lint_report.py audit/YYYY-MM-DD-full-site-audit.md
   ```
10. **Package.** Fill the README's re-run block. If `crawl.jsonl` is too big
    to commit (tens of MB), commit `crawl.jsonl.gz` instead: the scripts read
    either, and the report cites the `evidence/crawl/` folder. Never commit
    cookies, credentials or malicious payloads (hash them instead). [references/field-notes.md](references/field-notes.md)
    has the traps that cost past audits time.

## What each script gives you

| Script | Writes | Answers |
|---|---|---|
| `crawl.py` | `crawl/crawl.jsonl`, `crawl-meta.json`, `html/*.html.gz`, `text/` | Every URL as a non-JS crawler sees it; sitemaps from robots.txt; probes (should-404, llms.txt, scheme/host variants) |
| `onpage.py` | `onpage-summary.{json,txt}`, `pages.csv` | Empty shells, noindex, canonicals, duplicates, schema types, identical ratings, Organization sameAs, alt text, broken links, sitemap vs crawl, soft 404, llms.txt, `key_urls` |
| `robots_check.py` | `robots-check.txt`, `json/robots-check.json` | Per bot (search / training / user / token): which group applies, homepage verdict, pages blocked, deciding rule |
| `bot_access.py` | `bot-access.txt`, `json/bot-access.json` | Status, size, title per bot UA vs a browser; challenge pages; who is treated differently |
| `lint_report.py` | — | Whether the report meets the contract (exit 1 with the rule broken) |

Field names: [references/evidence-schema.md](references/evidence-schema.md).

## Common mistakes

| Mistake | Instead |
|---|---|
| "ChatGPT can't see your site" because GPTBot is disallowed | GPTBot is training; check OAI-SearchBot and ChatGPT-User (rule 5) |
| Reporting a bot as allowed because the UA test returned 200 | Add the verified-IP caveat; ask for server/CDN logs (rule 4) |
| Calling the homepage fine because it looks fine in a browser | Check its raw HTML word count and links (rule 3) |
| A findings list with no "what's fine" and no "needs access" | Both sections are required by the contract |
| Writing AI-visibility advice as if it were measured | Measured numbers come only from captured answers; otherwise "not run" |
| Fixing a spec, price or compliance conflict yourself | Report both values and let the owner decide (rule 8) |
| Internal IDs, issue numbers or tool-account details in the customer report | Keep them in the README; the report says "a capture problem on our side" |

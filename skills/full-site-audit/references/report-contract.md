# Report contract

What a full-site-audit report is, part by part. `scripts/lint_report.py`
checks the parts marked **[lint R*]**; the rest is judgment. Start from
`templates/report.md`.

## Files

```
audit/YYYY-MM-DD-full-site-audit.md   the report (for people)
audit/YYYY-MM-DD-findings.json        the same findings (for tools)
audit/evidence/...                    everything the report cites
```

## The report, in order

1. **Title** — `# <Brand>: Full Site, Search & AI-Visibility Audit` **[R1]**.
2. **Header block** — bold labels, one per line **[R2]**:
   - `**Company:**` legal operator, address, contact, founder if public.
   - `**Product:**` what it sells, how to buy, prices with units.
   - `**Sites audited:**` every URL in scope, with stack and hosting in a few words.
   - `**Prepared by:**` the auditor (your name or company).
   - `**Checked:**` `YYYY-MM-DD`, the UTC window, and the vantage point.
   - `**Scope:**` exact counts: pages crawled, sitemap URLs, what was only
     sampled and why, which live checks ran, the baseline's size.
3. `## How this was verified (read first)` **[R3]** — the method in bullets,
   naming evidence files. Always include: "what a crawler sees" means raw
   HTML without JavaScript; the User-Agent caveat (a 200 for a spoofed UA
   doesn't prove what the real crawler gets from its IP range — that needs
   server logs); performance is lab-only (unless PageSpeed Insights returned
   real-user data, which is then named as such); how the baseline was collected and
   that every answer was read by hand; "Items we could not verify from
   outside are marked **needs access**. Things that are fine are reported as
   fine."
4. `## Executive summary (plain language)` **[R3]** — one bold verdict
   sentence, then 4–7 numbered points (a bold claim plus sub-bullets with
   numbers and, where you have one, a verbatim AI quote). No jargon. Ends
   with `**What's fine (credit where due):**` **[R4]** — concrete bullets
   with numbers.
5. `## Findings ranked by impact` **[R3]** — one `### N. <claim in plain words> (<Severity>)`
   per finding, numbered from 1, most severe first **[R5]**. Each has
   **[R6]**:
   - the evidence: a table, exact counts, quoted text, and an
     `**Evidence:**` line naming files in backticks (`` `evidence/onpage-summary.txt` ``);
   - optionally `**Why it matters:**` (short);
   - `**Fix:**` numbered, concrete steps (header names, schema properties,
     exact URLs, rough effort). For owner decisions: options A/B and "our
     recommendation".
6. `## AI & search visibility baseline: who shows up instead of you` **[R3]** —
   per the `ai-visibility-baseline` skill: what was asked, what was usable
   (per engine, with reasons for each exclusion), branded, non-branded,
   head-to-heads, Google. Counts as "N of M" **[R8]**. If it was not run:
   say "Not run", why, and what it needs.
7. `## 30 / 60 / 90-day plan` **[R3]** — three themed phases; every item
   references a finding ("(finding 4)"):
   - days 1–30: fix what crawlers see, decide the owner decisions, verify
     Search Console / Bing Webmaster Tools, request recrawls;
   - days 31–60: pages that answer the questions the brand loses;
   - days 61–90: earn the mentions assistants cite; re-run the baseline
     monthly against named competitors.
8. `## Needs access / to verify` **[R3]** — always last. Search Console,
   server/CDN logs for verified bots, facts only the owner knows, what was
   sampled, field performance data (when none was available), unmeasured prompts.

Extra `##` sections (competitor research, a topic baseline, a security
incident) go between 6 and 7.

## Severity

Rank by how directly the issue stops the brand being **found**, **cited** or
**trusted** for the buyer questions in the baseline. An observed effect (a
lost question, an assistant's warning) promotes an issue; hygiene with no
observed effect stays Medium or Low.

| Severity | Use for | Examples |
|---|---|---|
| Critical | The brand is unreachable, invisible or harmed | server compromised; search/answer crawlers blocked at the edge; whole store an empty shell; key pages noindex; brand search resolves to another company; assistants decline to recommend for lack of evidence |
| High | Specific buyer questions lost, or trust damaged | homepage empty to crawlers; entity ambiguity; unverifiable headline claims; staff-written testimonials; prices that differ across pages; preview build indexed |
| Medium | Compounding hygiene | soft 404s with no indexing yet; schema details; thin authorship; llms.txt quality; DMARC; training-bot policy (as a decision) |
| Low | Small on-page items | titles over 60 characters; a missing alt; og:image |

A qualifier says why: `(High: trust and legal)`, `(Medium: a decision for you)`.
The first word must be Critical, High, Medium or Low **[R5]**.

## Writing rules

- **Plain words, second person.** "The file that tells Google which pages
  you have", not "sitemap XML". The brand name in headings.
- **Exact numbers, ISO dates, UTC times.** Evidence paths in backticks.
- **Verbatim quotes** of AI answers in italics with quotation marks, named
  engine, abridged with "…"; quote the *reason* an assistant gives, then map
  it to a fix. Label claims made by an assistant as the assistant's.
- **Honest denominators**: "N of M usable", per engine; brands named only
  because the prompt named them don't count.
- **Disclose tool problems** in plain words ("two answers were cut off
  mid-sentence and are not counted"), never hidden, never with internal
  ticket numbers, account names or IDs.
- **Owner decisions**: "This is your call; either answer works if it's
  consistent." Then options and a recommendation.
- **Hedge what you can't see**: "most likely", "a behaviour match, not a
  confirmed identification", "not a legal opinion".
- **No placeholders, no local file paths** **[R9]**.
- **Every cited evidence file exists** **[R7]**.

## findings.json

```json
{
  "site": "https://www.example.com/",
  "checked_utc": "2026-11-30T07:35:00Z",
  "findings": [
    {"n": 1, "check": "waf-blocks-bot", "severity": "High",
     "title": "Perplexity's and Claude's search crawlers are refused",
     "urls": ["https://www.example.com/"], "evidence": ["evidence/bot-access.txt"]}
  ],
  "fine": [
    {"check": "images-missing-alt", "note": "all 214 images have alt text"}
  ],
  "not_run": [
    {"check": "ai-visibility-baseline", "reason": "no answers were captured"}
  ]
}
```

- `findings` matches the report one to one: same order, numbers and
  severities **[R10]**.
- `check` is an ID from `scripts/checks.json` **[R10]**; several findings
  may share one.
- `fine` lists checks that passed, by the same IDs (it backs the "What's
  fine" bullets). A check is either a finding or fine, never both
  **[R10]**.
- `not_run` lists what you could not do and why.

# [brand]-audit

Audit workspace for **[Brand]** ([domain]): [one paragraph: who the company is, what it sells, each site in scope with its stack and how much of it was crawled].

| Path | Contents |
|---|---|
| `audit/YYYY-MM-DD-full-site-audit.md` | The report |
| `audit/YYYY-MM-DD-findings.json` | The same findings, machine-readable |
| `audit/evidence/crawl/` | `crawl.jsonl(.gz)`, `crawl-meta.json`, `sitemap-urls.json`, raw HTML in `html/`, robots/sitemaps in `text/` |
| `audit/evidence/` | `onpage-summary.{txt,json}`, `pages.csv`, `robots-check.txt`, `bot-access.txt`, `agent-and-offsite-checks.txt`, `json/` |
| `audit/evidence/wellknown/` | robots.txt, llms.txt, sitemaps, `.well-known/*` as served |
| `audit/evidence/screenshots/` | Desktop and mobile renders, `rendered.json` |
| `audit/evidence/render/` | No-browser route: TopCited URL analyses (rendered vs raw HTML), one JSON per page |
| `audit/evidence/lighthouse/` | Lighthouse mobile JSON per page (`*-psi.json` when run through PageSpeed Insights) |
| `audit/evidence/visibility/` | Baseline: `topics.json`, `answers.jsonl`, SERP captures, `baseline-summary.txt` |

Re-run (from the workspace root; `S` = the full-site-audit skill's `scripts/` folder):

```bash
python3 $S/crawl.py [start URL] --out audit/evidence/crawl [--host ...]
python3 $S/onpage.py audit/evidence/crawl --out audit/evidence
python3 $S/robots_check.py audit/evidence/crawl --out audit/evidence
python3 $S/bot_access.py [key URLs] --out audit/evidence
python3 $S/lint_report.py audit/YYYY-MM-DD-full-site-audit.md
```

Notes: [rate limits hit, hosts that blocked plain fetchers, anything a re-runner needs to know. Internal IDs (monitoring sets, accounts) go here, never in the report.]

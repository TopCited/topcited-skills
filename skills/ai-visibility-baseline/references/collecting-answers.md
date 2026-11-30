# Collecting answers

Whatever the route, the result is `answers.jsonl`: one line per answer (or
search results page), so counting and grading don't depend on the tool.

## answers.jsonl

```json
{"topic": "visibility", "category": "non_branded", "type": "llm_prompt", "engine": "chatgpt",
 "query": "Who makes hand-spun copper kettles in the UK? Name specific companies.",
 "captured_utc": "2026-11-30T08:02:11Z", "method": "web-ui-signed-out", "status": "complete",
 "text": "<the full answer, verbatim>", "sources": [{"url": "https://...", "title": "..."}]}
{"topic": "visibility", "category": "non_branded", "type": "search_keyword", "engine": "google",
 "query": "copper kettle uk", "captured_utc": "2026-11-30T08:05:40Z", "method": "browser-signed-out",
 "status": "complete", "results": [{"rank": 1, "url": "https://...", "title": "..."}],
 "ai_overview": "<text, or null if none was shown>"}
```

| Field | Values |
|---|---|
| `topic`, `category` | as in topics.json: `sentiment`/`branded`, `visibility`/`non_branded`, `exposure`, `preference` |
| `type` | `llm_prompt` or `search_keyword` |
| `engine` | `chatgpt`, `gemini`, `perplexity`, `claude`, `copilot`, `google`, `bing`, … |
| `method` | `web-ui-signed-out`, `web-ui-signed-in`, `api`, `api-with-search`, `topcited` — answers differ by method, so record it |
| `status` | `complete` (read and whole), `truncated`, `refused`, `blocked` (sign-in/cookie/bot wall), `empty`, `error`, `skipped` |
| `verdict` | preference only, after reading: the brand name that won, `tie`, or `neither` |
| `sentiment` | branded only, after reading: `positive`, `mixed`, `cautious`, `negative` |
| `notes` | anything a re-reader needs (re-run of …, wrong facts stated) |

`query` must match topics.json exactly.

## Route 1: TopCited

With the `topcited` CLI (see the `topcited-api` skill): one query set per
topic, every competitor tracked, `--manual` runs, `--dry-run` before every
run (each query × engine costs credits). Then:

- `topcited monitor results --set <set>` gives mention rates, gaps and share
  of voice from TopCited's own brand matching;
- `topcited api monitoring/runs -f query_set_id=<id> --paginate` lists every
  run with its engine and status — use it for the "what we could use" counts.

The public API does not return the answer text itself. So either report
TopCited's numbers as TopCited-computed (say so: "mention rates from
TopCited's brand matching"), or, for quotes and hand-read verdicts, capture
the same prompts yourself by route 2 and count those. Don't present
machine-matched numbers as hand-read. A run that was skipped or failed is
a line with that status, not a missing line.

## Route 2: by hand, or through an engine's API

- A fresh, **signed-out** session (or private window) per prompt, no custom
  instructions, location noted. Paste the full answer verbatim, including
  its source list.
- Through an API, use the variant with web search if the consumer product
  searches the web; record `method: api-with-search`. API answers aren't
  the consumer app's; say which you used.
- Search engines: a real browser, signed out, `hl=en&gl=us` (or the
  market's); save the top 10 results and whether an AI Overview appeared
  (and its text and sources). Respect the engine's terms; for volume, use a
  search API you have a key for.

## Re-runs

Re-run an unusable answer once (a new line; keep the old one with its
status). Whatever is still unusable goes in the report as "not yet
measured". Start collection early in the audit: some engines cap daily use.

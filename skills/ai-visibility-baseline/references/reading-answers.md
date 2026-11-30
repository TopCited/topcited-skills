# Reading answers and writing the section

## Deciding `status`

| You see | status |
|---|---|
| A whole answer that addresses the prompt (a refusal with reasons is also a finding: note it) | `complete` |
| It stops mid-sentence, or only a status line ("Searching…", "Comparing options") | `truncated` |
| "I can't help with that" with no answer | `refused` |
| Sign-in page, cookie wall, bot check, "unusual traffic" | `blocked` |
| Nothing, or only whitespace | `empty` |

`baseline_summary.py` lists `complete` answers that are short, end without
punctuation or look like a wall as SUSPECT; re-read them.

## For each usable answer, note

- Is the brand named? In what position among tracked brands? Who is named
  instead, in order?
- What sources does it cite (the brand's own pages, roundups, Reddit,
  directories)? Those are the pages to win mentions on.
- What does it get wrong (prices, owner, location, features)?
- Branded: the verdict and the reasons given ("no independent reviews",
  "no physical address") — each reason maps to a fix.
- Preference: who it picks, and why. Set `verdict`.

## Counting

- Usable = `complete`. Per engine: "ChatGPT: 10 of 10 usable; Gemini: 8 of
  10 (two cut off)".
- **Mention rate**: answers naming the brand ÷ usable unprompted answers
  (the visibility topic plus the exposure prompts: none of them names the
  brand), per engine and overall.
- **Share of voice**: answers naming each brand ÷ the sum of those counts
  over all tracked brands. Say which definition you use; when an alias is
  broad (a rival called "Atlas Search" with the alias "Atlas"), its number
  is an upper bound — say so.
- Brands named only because the prompt named them are excluded.
- If an engine favours its own product in head-to-heads, report it per
  engine and flag it.
- Sentiment tags from a tool are not a verdict; read the answer.

## The report section

```markdown
## AI & search visibility baseline: who shows up instead of you

**What was asked:** N non-branded and N branded prompts on ChatGPT and Gemini
(signed out, US, YYYY-MM-DD), N head-to-heads, and N Google searches.

**What we could use:**
- ChatGPT: N of N usable.
- Gemini: N of N usable. [Which were excluded and why, in plain words.]
- Not yet measured: [prompts still unusable after one re-run].
- **In total:** <Brand> is named in **N of M usable non-branded answers.**

### Non-branded: <Brand> is named in N of M usable answers
| Question (abridged) | ChatGPT names | Gemini names | <Brand>? |

### Branded: [the verdict in a few words]
[Correct facts, wrong facts, the verdict quoted, the reasons, the alternatives offered.]

### Head-to-heads: <Brand> wins N of M
| Matchup (job) | ChatGPT picks | Gemini picks | Reason given |

### Google: who owns the results
[Brand searches, site: estimate, who ranks for each category term, AI Overviews and their sources.]
```

Disclose tool problems in plain words ("two Gemini answers were cut off
mid-sentence and are not counted"). Never put internal IDs, account names or
ticket numbers in a customer-facing section; they belong in the workspace
README.

## Not run

If no answers could be captured, the section is one paragraph: "Not run:
<why>. Running it needs <a TopCited account / an hour of signed-out
sessions / API keys>." Add it to "Needs access" and to `findings.json →
not_run`. Do not fill the gap with general advice presented as findings.

---
name: ai-visibility-baseline
description: Use when measuring how AI assistants (ChatGPT, Gemini, Perplexity, Claude, Google AI Overviews) and search engines talk about a brand — choosing the prompts, keywords and competitors, collecting the answers, and turning them into honest counts (mention rate, share of voice, sentiment, head-to-head wins) and quotes. Also when re-running or redesigning an existing baseline, or writing the "who shows up instead of you" section of an audit.
---

# AI-visibility baseline

A dated, repeatable measurement of what assistants and search engines say
when buyers ask the questions a brand should win. It answers three things,
one topic each: **how they describe the brand** (sentiment), **whether they
name it unprompted** (visibility), and **whether it beats named rivals**
(comparison). Every number traces to a captured answer someone read.

## The rules

1. **Only captured answers count.** No estimates, no "assistants likely…".
   If you couldn't collect answers, the baseline is *not run* — say so.
2. **Read every answer.** A run marked "success" can be cut off, a status
   line, a sign-in wall or a refusal. Status `complete` is your judgment
   after reading, not the tool's.
3. **Honest denominators.** "Named in 3 of 20 usable answers", per engine,
   with every exclusion and its reason.
4. **One question type per topic.** Branded, non-branded and comparison
   questions answer different things; mixing them in one set blurs all three.
5. **Brands named in the prompt don't count** as mentioned in that answer.
6. **Verdicts are read, not inferred.** Who "wins" a head-to-head comes from
   reading the answer; mention tags and sentiment scores don't decide it.
7. **Quote, don't paraphrase,** when the wording is the finding ("I'd wait
   for independent reviews before ordering …"), and attribute it to the engine.

## Workflow

1. **Brief.** From the site: what the brand sells, to whom, at what price,
   its distinctive features, markets and languages, and the domain.
2. **Competitors.** Candidates from four sources, then filter:
   [references/topic-design.md](references/topic-design.md#competitors).
3. **Topics.** Write `audit/evidence/visibility/topics.json` from
   [templates/topics.json](templates/topics.json): the three topics, 10
   prompts each plus 5–9 search keywords, rules in
   [references/topic-design.md](references/topic-design.md). Show the list
   to the requester before spending anything.
4. **Collect** with whichever route you have, recording each answer as one
   line of `answers.jsonl`:
   [references/collecting-answers.md](references/collecting-answers.md).
   - **TopCited** (`topcited` CLI): create the sets, run them, export —
     follow the `topcited-api` skill
     ([../topcited-api/SKILL.md](../topcited-api/SKILL.md)); dry-run first, it
     costs credits.
   - **By hand or by API**: a fresh, signed-out session per prompt, saved
     verbatim.
5. **Read** each answer and set `status` (and `verdict` for head-to-heads,
   `sentiment` for branded): [references/reading-answers.md](references/reading-answers.md).
6. **Count:**
   ```bash
   # B = this skill's scripts/ folder; run from the audit workspace
   python3 $B/baseline_summary.py audit/evidence/visibility/topics.json audit/evidence/visibility/answers.jsonl
   ```
   Re-read anything it lists as SUSPECT; re-run unusable prompts once; list
   the rest as "not yet measured".
7. **Write** the section: what was asked, what was usable, non-branded,
   branded, head-to-heads, search — template and wording in
   [references/reading-answers.md](references/reading-answers.md#the-report-section).
8. **Repeat monthly** with the same `topics.json` (deactivate, never delete,
   a query you retire, so history stays comparable).

## Quick reference

| Topic | Questions | You read | You report |
|---|---|---|---|
| Brand sentiment | 10 branded prompts: legit?, pros/cons, accuracy of the main feature, worth paying?, who's behind it, privacy, what is it and cost; + branded searches (review, legit, reddit, pricing) | the verdict and its reasons; facts it gets wrong; alternatives it suggests | "N of M usable answers advise caution", quotes, wrong facts |
| Category visibility | 10 non-branded prompts, one per product line, persona, price band or use case; + long-tail searches | is the brand named, in what position, who is named instead | "named in N of M", per engine; who wins each question |
| Competitor comparison | 3 "alternatives to <rival>" prompts + head-term searches (exposure); 7 "<Brand> or <Rival>: which for <job>? Pick one and explain why." (preference) | share of voice; each verdict and its reason | SoV table; "wins N of M head-to-heads"; the reasons |

## Common mistakes

| Mistake | Instead |
|---|---|
| Counting every "success" run | Read each; `complete` only when the answer is whole |
| One mixed set of prompts | Three topics, no query in two topics |
| Brand without the domain in branded prompts | "Acme (acme.com)": name collisions are common |
| A competitor that was acquired or discontinued | Verify each is still sold before running head-to-heads |
| Brand always named first in head-to-heads | Alternate the order to offset position bias |
| Letting an engine judge its own product | Report per engine; flag self-preference |
| A long brand name for matching | Match the shortest unambiguous form plus aliases |
| Reporting an engine whose results are junk | Check results are on-topic; drop and disclose |

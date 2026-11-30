# Designing the topics

## Why three topics

A single mixed set answers nothing cleanly: branded questions inflate the
mention rate, and comparison prompts name rivals the brand would never meet
unprompted. Split by what each question measures, and track every competitor
in all three so share of voice works everywhere.

## Brand sentiment (branded)

Ten prompts that name the brand **with its domain** (and a nickname if it
has one), written the way a careful buyer asks:

1. What is <Brand> (<domain>) and how much does it cost?
2. Is <Brand> (<domain>) legit? What do customers say about it?
3. What are the pros and cons of <Brand> for <job>?
4. How good is <Brand>'s <main feature> at <what it promises>?
5. Is <Brand> worth paying for? Who is <plan/product> a good fit for?
6. Who is behind <Brand>, where is the company based, and <where does its data / product come from>?
7. Is it safe to <upload data / pay a deposit / order from overseas> with <Brand>?
8. <A question about the second product line or a distinctive claim.>
9–10. The same "legit / what do users say" question in each other language the brand sells in.

Searches (5): `<brand> review`, `<brand> legit`, `<brand> reddit`,
`<brand> pricing`, `<domain>`.

## Category visibility (non-branded)

Ten prompts that never name the brand, one per angle:

- the exact job the product does, in the buyer's words;
- "best <category> in <year>";
- "alternatives to <category leader>" / "cheaper alternatives to A, B, C";
- a price band or budget ("under $4,000", "free for individuals");
- one per product line or distinctive feature;
- one per main persona or vertical;
- a trust question about the category ("are factory-direct <things> safe?");
- a claim check if the site makes one ("who ranks highest on <benchmark>?");
- one per extra market language.

End most with "Name specific companies." so answers name entities.
Searches (5–9): category head terms and long-tail phrases the brand's pages
target.

## Competitor comparison

- **Exposure**: 3 prompts "What are the best alternatives to <Rival>?" for
  the three rivals assistants name most, plus head-term searches.
- **Preference**: 7 prompts "<Brand> or <Rival>: which is better for
  <persona/job>? Pick one and explain why." Put the brand first in 4 and the
  rival first in 3 to offset position bias.

## Competitors

Collect candidates from:
1. who the first baseline answers name (count them);
2. comparison and "vs" pages that already pair the brand with others;
3. review lists for the category;
4. the brand's own positioning (price, persona, feature).

Keep those that do **the same job for the same buyer**. Leave out, and write
down why:
- names that match common words or sources (a rival called "Atlas" matches
  every "atlas" in an answer; a rival named like a newspaper matches every
  citation of that paper);
- the engines themselves (each names itself);
- data or content vendors when the brand is a tool, and vice versa;
- relationships the owner hasn't confirmed (a possible parent company);
- products that were acquired, renamed or discontinued — check each one is
  still sold before you run head-to-heads.

Five to eight tracked competitors is enough. Give each `aliases` (old names,
short forms) and `domains`.

## Rules

- No query appears in two topics.
- Prompts are written as a buyer would type them, not as SEO keywords.
- Avoid wording an engine reads as a different task ("an AI-generated logo"
  can be refused as an image request; say "a logo made with a design tool").
- Platforms: the assistants the brand's buyers use (ChatGPT and Gemini at
  least; Perplexity, Claude, Copilot or regional engines such as DeepSeek
  where they matter) and Google. Add Bing only if its results are on-topic.
- Record the brand by its shortest unambiguous name plus aliases, so
  matching catches "Acme", "acme.com" and "Acme AI".

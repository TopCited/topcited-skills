# TopCited Skills

Agent Skills that teach an AI coding agent — Claude Code, Codex, or anything else
that can read Markdown — how to do SEO and **GEO** (Generative Engine
Optimization: being found and cited by ChatGPT, Claude, Gemini and Perplexity),
and how to drive [TopCited](https://topcited.ai) on your behalf through the
`topcited` CLI.

These are the same skills TopCited's own hosted agent runs on. This repo is the
single source of truth for them.

| Skill | What it gives your agent |
|---|---|
| [`seo-geo`](skills/seo-geo) | A cited, dated knowledge base: technical SEO, entity & authority, content strategy, GEO, measurement, distribution playbooks. Read before making a judgment call, instead of answering from memory. |
| [`topcited-api`](skills/topcited-api) | How to drive TopCited with the `topcited` CLI: install, sign-in, a command cheat-sheet, the agent contract (JSON, exit codes, `--wait`, `--dry-run`), and per-feature guides (when, why, what it costs, how it fails). |
| [`visibility-workflow`](skills/visibility-workflow) | An eight-stage engagement that takes a brand from "no idea if we're visible" to a measured, improved baseline — using the two skills above. |
| [`full-site-audit`](skills/full-site-audit) | An evidence-backed audit of a whole website for its owner or a prospect: crawl, crawler access per bot, entity and trust, ranked findings, a 30/60/90-day plan, and a report contract with a linter. Bundled stdlib-only scripts; no account needed. |
| [`ai-visibility-baseline`](skills/ai-visibility-baseline) | How to measure what assistants and search engines say about a brand: three topics (sentiment, visibility, comparison), competitor selection, capturing answers, and counting them honestly. Works with TopCited or with answers you capture yourself. |

Install them together. `visibility-workflow` orchestrates `seo-geo` and
`topcited-api`; `full-site-audit` uses `ai-visibility-baseline` and `seo-geo`;
`topcited-api` defers SEO judgment to `seo-geo`. They reference each other by
relative path, so they need to sit as siblings.

## Install

None of these need Git, and they work the same on Windows, macOS and Linux.

### Claude Code (plugin)

Run these two commands in a terminal (PowerShell, cmd, bash or zsh), one after the
other. You need Claude Code 2.1.224 or later (`claude update`), and a new terminal
after you install it. Claude Code downloads the plugin as a zip over HTTPS.

```text
claude plugin marketplace add https://topcited.ai/claude-plugins.json
```

```text
claude plugin install topcited-skills@topcited
```

If `/plugin marketplace add TopCited/topcited-skills` worked for you before, skip the
first command. That older route clones the repo, so it fails without Git; if it
failed for you, run both.

Inside a Claude Code session the same steps are `/plugin marketplace add https://topcited.ai/claude-plugins.json`
and `/plugin install topcited-skills@topcited`. Enter them one at a time rather than
pasting both, and when the install panel opens, choose **Install for you (user scope)**.

### Codex and other agents (download)

This puts the three skills in `~/.agents/skills`, which Codex reads. For Claude
Code without the plugin, use `~/.claude/skills` instead. Run it again to update.

macOS, Linux:

```sh
mkdir -p ~/.agents/skills
curl -fsSL https://github.com/TopCited/topcited-skills/archive/refs/heads/main.tar.gz | tar -xz -C ~/.agents/skills --strip-components=2 topcited-skills-main/skills
```

Windows (PowerShell):

```powershell
New-Item -ItemType Directory -Force "$HOME\.agents\skills" | Out-Null
curl.exe -fsSL -o "$env:TEMP\topcited-skills.zip" https://github.com/TopCited/topcited-skills/archive/refs/heads/main.zip
tar -xf "$env:TEMP\topcited-skills.zip" -C "$HOME\.agents\skills" --strip-components=2 topcited-skills-main/skills
Remove-Item "$env:TEMP\topcited-skills.zip"
```

For one project rather than your whole machine, put them in the repo's
`.agents/skills/` (Codex) or `.claude/skills/` (Claude Code) instead.

### Any agent (no install)

Everything here is plain Markdown, so an agent that can fetch a URL needs no
install at all — point it at a raw file and it will follow the links from there:

```
https://raw.githubusercontent.com/TopCited/topcited-skills/main/skills/seo-geo/SKILL.md
https://raw.githubusercontent.com/TopCited/topcited-skills/main/skills/topcited-api/SKILL.md
https://raw.githubusercontent.com/TopCited/topcited-skills/main/skills/visibility-workflow/SKILL.md
https://raw.githubusercontent.com/TopCited/topcited-skills/main/skills/full-site-audit/SKILL.md
https://raw.githubusercontent.com/TopCited/topcited-skills/main/skills/ai-visibility-baseline/SKILL.md
```

Each `SKILL.md` opens with YAML frontmatter (`name`, `description`) and a routing
table saying what to read next. Two caveats when fetching rather than installing:
the internal links are **relative paths**, so resolve them against the file's own
directory; and `topcited-api` / `visibility-workflow` need the `topcited` CLI
installed (below).

Pin to a tag or commit SHA instead of `main` if you need the content to stay put.

## Install the CLI and sign in

`seo-geo` needs nothing, and `full-site-audit` needs only Python 3.
`ai-visibility-baseline` uses TopCited when you have it, or answers you capture
yourself. `topcited-api` and `visibility-workflow` drive TopCited
through the `topcited` CLI:

macOS, Linux:

```sh
curl -fsSL https://topcited.ai/install.sh | sh
```

Windows (PowerShell):

```powershell
irm https://topcited.ai/install.ps1 | iex
```

Then sign in, and approve in the browser:

```text
topcited auth login
```

`auth login` prints a URL and a code and waits while you approve; it stores an
API key named `topcited-cli on <hostname>`. For CI or a headless agent, create a
key under **Settings → Profile → API keys** instead and set it in the
environment. Keys act as you with full rights over your account, **expire after
90 days**, and you can hold up to 5.

| Variable | Required | Default | What it is |
|---|---|---|---|
| `TOPCITED_API_KEY` | no (yes for CI) | — | A personal key; overrides the one `auth login` stored. Treat it like a password. |
| `TOPCITED_BASE_URL` | no | `https://api.topcited.ai` | API base. |
| `TOPCITED_BRAND` | no | — | Brand the CLI acts on for one session. |
| `TOPCITED_UI_URL` | no | `https://topcited.ai` | Web app base, used only to build links shown to you. |

The API and the web app are different hosts — if you override one, override both.
`topcited doctor` checks config, sign-in, connectivity and version skew.

### A note on spending

Most TopCited operations consume T-coins (credits) from your plan. The skills are
written to check `topcited usage` — which is free — and to run `--dry-run` and
ask you before spending. The CLI never prompts without a terminal, so if you wire
these skills into an unattended automation you are removing that confirmation
step; put your own budget guard in front of it.

## Repo layout

```
skills/
  seo-geo/              SKILL.md + knowledge/
  topcited-api/         SKILL.md + references/
  visibility-workflow/  SKILL.md + stages/ + templates/
  full-site-audit/      SKILL.md + references/ + scripts/ + templates/
  ai-visibility-baseline/ SKILL.md + references/ + scripts/ + templates/
evals/                  behavioral eval cases (claude plugin eval)
tests/                  deterministic tests + the fixture site
.claude-plugin/         Claude Code plugin + marketplace manifests
                        (url-marketplace.json: the same marketplace, installed
                        over HTTPS without Git)
```

The API reference is the public OpenAPI spec at
`https://api.topcited.ai/api/v1/openapi.public.json`; the guides under
`topcited-api/references/` cover only what the CLI's `--help` can't.

## Testing

The skills are tested so they can't drift silently: deterministic checks on
every PR (the audit scripts against a fixture site with planted defects, the
report contract, grader calibration) and behavioral evals in Claude Code,
with and without the skills, on a schedule. See [evals/README.md](evals/README.md).

```bash
python3 -m pip install pyyaml && python3 -m unittest discover -s tests
```

## Contributing

Issues and PRs welcome, especially: a knowledge file that has gone stale (each
carries a `last-verified` date and its sources), a guide that no longer
matches the CLI or the API, or a stage that reads as jargon to a non-expert.

## License

[MIT](LICENSE). The knowledge files cite third-party sources; those citations are
links, not redistribution of the cited work.

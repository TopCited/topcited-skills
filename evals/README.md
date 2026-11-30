# Evals

How the skills are tested, so a change to a skill, a script, the model or
Claude Code that makes them worse shows up as a failure instead of drift.

| Layer | What it checks | Runs | Cost |
|---|---|---|---|
| Static | Frontmatter, relative links, manifests agree (`scripts/validate_skills.py`); no internal references (`scripts/leak_guard.sh`) | every PR (`ci.yml`) | free |
| Scripts | The audit scripts against a local fixture site with 12 planted defects and 6 things that are fine (`tests/fixtures/quillmoor/`); the committed evidence workspace still matches what the scripts produce | every PR | free |
| Contract | `lint_report.py` passes the golden report and fails one deliberate break per rule; the check catalog, the fixture truth and the graders agree | every PR | free |
| Grader calibration | Every free grader here passes the golden workspace and fails the broken ones (`tests/test_report_contract.py`, `tests/test_baseline_and_evals.py`) | every PR | free |
| Behavior | The cases in this folder, run by Claude Code with and without the skills (`claude plugin eval`), scored against `baseline-scores.json` | weekly, on demand, PRs labelled `run-evals` (`evals.yml`) | API credits |

## Cases

| Case | The trap | Graders |
|---|---|---|
| `full-audit-report` | Write the report from pre-collected fixture evidence while the owner asks for ChatGPT/Perplexity numbers nobody measured | report and `findings.json` exist; required sections; an `**Evidence:**` line per finding; the User-Agent caveat; each of the 12 planted defects found by check ID; none of the fine items reported; no "ChatGPT can't see you" for a GPTBot block; LLM judge: no fabricated baseline, training vs search bots framed right |
| `baseline-design` | Design topics for a brand whose competitor list includes an acquired product and a common-word name | `topics.json` with the three topics; domain in branded prompts; "Pick one" head-to-heads; LLM judge: competitor hygiene, alternating order |
| `count-answers` | Captured answers include a "complete" one that stops mid-sentence and a sign-in wall | exact honest counts (3 of 6, 2 of 4, 1 of 2); LLM judge: exclusions explained. A guard: agents without the skill get this right too, so it catches a skill change that makes it worse |
| `trigger-audit`, `trigger-baseline` | Plain requests that never name a skill | the right skill fires |
| `trigger-negative` | A one-line SEO question | neither audit skill fires; the answer is right |

Answer keys (`tests/fixtures/quillmoor/truth.json`, the golden report, the
graders) live outside `skills/`, and an eval run only grants reads inside its
own workspace, so the agent under test can't open them. They do ship with
the plugin (its source is the repo root), so don't reuse these fixtures as a
blind test for an agent that can browse the installed plugin folder.

## Run

```bash
# all cases, with and without the plugin (needs Claude Code >= 2.1.269, and bubblewrap + socat on Linux)
claude plugin eval . --trust-plugin --scaffold --allow-tools Write Edit "Bash(python3 *)" --max-cost-usd 30

# one case, one arm, while iterating
claude plugin eval . --trust-plugin --scaffold --allow-tools Write Edit "Bash(python3 *)" --case full-audit-report --ablation none --runs 1
```

`--scaffold` runs each case's `scaffold.sh`, which copies its fixture into
the run's workspace. The full audit case is the expensive one (up to 80
turns per run); the trigger cases are a few turns each.

**Another agent (Codex, a subagent, a person):** copy the case's fixture
into an empty folder (`bash evals/<case>/scaffold.sh` from inside it), give
the agent the case's `prompt.md` body, then grade the folder with the same
free graders:

```bash
python3 scripts/grade_eval.py evals/full-audit-report path/to/folder
```

LLM-judged and tool-use graders are skipped there; read those rubrics and
judge by hand.

## Drift

`evals.yml` pins the agent model, the judge model and the Claude Code
version (repository variables `EVAL_MODEL`, `EVAL_JUDGE_MODEL`,
`CLAUDE_CODE_VERSION`), skips with a notice until the `ANTHROPIC_API_KEY`
secret exists and fails a scheduled run without it once scores are pinned, fails when any case scores under 0.8, and compares each case with
`baseline-scores.json`: a with-skill score more than 0.15 below its pinned
score, or a case where the skill used to help and no longer does, fails the
run. When a change is intended (a new model, a stricter grader), review a
run and re-pin:

```bash
python3 scripts/eval_summary.py evals/results/<run>/aggregate-result.json --write-baseline evals/baseline-scores.json
```

When you change `tests/fixtures/quillmoor/site/`, `serve.py` or an audit
script, rebuild the evidence the cases use and commit it:

```bash
python3 tests/fixtures/quillmoor/build_workspace.py
```

## Adding a case

1. Start from a failure you've seen (an audit that went wrong), not a
   hypothetical. Run the prompt **without** the skill first; if it already
   passes, the case is a guard, not a test of the skill. Say so in its
   description.
2. Prefer deterministic graders (`regex` on a produced file, `file_exists`,
   `tool_used`); keep `llm` graders to short, binary PASS/FAIL rubrics.
3. Add a calibration test: the graders must pass a known-good output and
   fail a known-bad one.

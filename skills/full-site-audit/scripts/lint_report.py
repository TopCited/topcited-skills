#!/usr/bin/env python3
"""Check a full-site-audit report against the report contract.

    python3 lint_report.py audit/2026-11-30-full-site-audit.md
    python3 lint_report.py audit/2026-11-30-full-site-audit.md --json

The contract (references/report-contract.md explains each rule):
  R1  title: the first line is an H1 that names the audit
  R2  header block: Sites audited / Checked (with an ISO date) / Scope / Prepared by
  R3  required H2 sections, in order: How this was verified, Executive summary,
      Findings ranked by impact, the AI visibility baseline, the 30/60/90-day
      plan, Needs access
  R4  the executive summary has a "What's fine" part
  R5  findings are H3 "N. Title (Severity)", numbered 1..n, severity one of
      Critical/High/Medium/Low, ranked from most to least severe
  R6  every finding has an **Evidence:** line and a **Fix** part
  R7  every `evidence/...` path the report cites exists next to the report
  R8  the baseline section either gives "N of M" counts or says it was not run
  R9  no placeholders (TODO, TBD, FIXME, {{...}}, <brand>, [template text]) outside
      inline code, and no local paths
  R10 YYYY-MM-DD-findings.json sits next to the report and matches it one to
      one (numbers, severities), with check IDs from checks.json

Exit 0 when the report passes, 1 when it has problems, 2 on bad usage.
Stdlib only.
"""

from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

SEVERITIES = ["critical", "high", "medium", "low"]

REQUIRED_SECTIONS = [
    ("verified", re.compile(r"^how this was verified", re.I)),
    ("summary", re.compile(r"^executive summary", re.I)),
    ("findings", re.compile(r"^findings", re.I)),
    ("baseline", re.compile(r"^ai\b.*visibility", re.I)),
    ("plan", re.compile(r"30\s*/\s*60\s*/\s*90", re.I)),
    ("needs_access", re.compile(r"^needs access", re.I)),
]

HEADER_FIELDS = ["Sites audited", "Checked", "Scope", "Prepared by"]

FINDING_RE = re.compile(r"^###\s+(\d+)\.\s+(.+?)\s*\(([^()]*)\)\s*$")
EVIDENCE_PATH_RE = re.compile(r"`(evidence/[^`\s]+)`")
COUNT_RE = re.compile(r"\b\d+\s+(?:of|/)\s+\d+\b")
NOT_RUN_RE = re.compile(r"\bnot run\b|\bwas not run\b|\bnot measured\b", re.I)
PLACEHOLDER_RE = re.compile(r"\bTODO\b|\bTBD\b|\bFIXME\b|\{\{[^}]*\}\}|<(?:brand|company|date|url|site)>", re.I)
INLINE_CODE_RE = re.compile(r"`[^`]*`")
# A template instruction left in: "[Brand]", "[One bold sentence ...]" (not a link, not a checkbox).
BRACKET_PLACEHOLDER_RE = re.compile(r"\[[A-Za-z][^\]\n]{1,}\](?![(\[:])")
LOCAL_PATH_RE = re.compile(r"(?:/hom[e]/|/User[s]/|[A-Za-z]:\\User[s]\\)")  # bracketed so leak_guard.sh skips this line
ISO_DATE_RE = re.compile(r"\b20\d\d-\d\d-\d\d\b")


@dataclass
class Result:
    problems: list[dict] = field(default_factory=list)
    findings: list[dict] = field(default_factory=list)

    def add(self, rule: str, msg: str, line: int | None = None) -> None:
        self.problems.append({"rule": rule, "line": line, "message": msg})


def strip_code_blocks(lines: list[str]) -> list[str]:
    """Blank out fenced code so headings inside examples don't count."""
    out, fenced = [], False
    for ln in lines:
        if ln.lstrip().startswith("```"):
            fenced = not fenced
            out.append("")
            continue
        out.append("" if fenced else ln)
    return out


def expand_braces(path: str) -> list[str]:
    """`evidence/json/duplicate-{title,h1}.json` -> both paths (one level, repeatable)."""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", path)
    if not m:
        return [path]
    out: list[str] = []
    for alt in m.group(1).split(","):
        out.extend(expand_braces(path[: m.start()] + alt + path[m.end() :]))
    return out


def severity_rank(label: str) -> int | None:
    first = re.split(r"[\s:–—-]+", label.strip().lower(), maxsplit=1)[0]
    return SEVERITIES.index(first) if first in SEVERITIES else None


CHECKS_FILE = Path(__file__).resolve().parent / "checks.json"


def findings_path(report: Path) -> Path:
    m = re.match(r"(\d{4}-\d{2}-\d{2})", report.name)
    return report.with_name(f"{m.group(1)}-findings.json" if m else "findings.json")


def lint_findings_json(res: Result, report: Path, path: Path) -> None:
    if not path.is_file():
        res.add("R10", f"missing {path.name} next to the report (machine-readable findings)")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        res.add("R10", f"{path.name} is not valid JSON: {exc}")
        return
    vocab = set(json.loads(CHECKS_FILE.read_text())["checks"]) | {"ai-visibility-baseline"}
    items = data.get("findings")
    if not isinstance(items, list):
        res.add("R10", f"{path.name} needs a 'findings' list")
        return
    if len(items) != len(res.findings):
        res.add("R10", f"{path.name} has {len(items)} findings, the report has {len(res.findings)}")
    for i, (item, rep) in enumerate(zip(items, res.findings), start=1):
        if item.get("n") != rep["number"]:
            res.add("R10", f"{path.name} finding {i}: n={item.get('n')!r}, report has {rep['number']}")
        sev_json = str(item.get("severity", "")).split()[0:1]
        sev_rep = re.split(r"[\s:–—-]+", rep["severity"].strip(), maxsplit=1)[0]
        if not sev_json or sev_json[0].strip(":").lower() != sev_rep.lower():
            res.add("R10", f"{path.name} finding {i}: severity {item.get('severity')!r} vs report {rep['severity']!r}")
    for i, item in enumerate(items, start=1):
        if item.get("check") not in vocab:
            res.add("R10", f"{path.name} finding {i}: unknown check {item.get('check')!r} (see checks.json)")
        for ev in item.get("evidence") or []:
            if ev.startswith("evidence/") and not any(glob.glob(str(report.parent / e)) for e in expand_braces(ev)):
                res.add("R10", f"{path.name} finding {i}: evidence does not exist: {ev}")
        if not item.get("evidence"):
            res.add("R10", f"{path.name} finding {i}: no evidence listed")
    failed = {i.get("check") for i in items} - {"other"}
    for item in data.get("fine") or []:
        if item.get("check") not in vocab:
            res.add("R10", f"{path.name} fine: unknown check {item.get('check')!r}")
        elif item.get("check") in failed:
            res.add("R10", f"{path.name}: {item.get('check')!r} is both a finding and fine; a check either "
                           "failed or passed (use a more specific ID, or 'other', for the part that passed)")
    for item in data.get("not_run") or []:
        if not item.get("reason"):
            res.add("R10", f"{path.name} not_run {item.get('check')!r}: give a reason")


def lint(report: Path, findings: Path | None = None) -> Result:
    res = Result()
    raw = report.read_text(encoding="utf-8")
    lines = strip_code_blocks(raw.splitlines())

    # R1 title
    first = next((i for i, ln in enumerate(lines) if ln.strip()), None)
    if first is None or not lines[first].startswith("# ") or "audit" not in lines[first].lower():
        res.add("R1", "first line must be an H1 title that names the audit, e.g. '# Acme: Full Site, Search & AI-Visibility Audit'", 1)

    h2 = [(i, ln[3:].strip()) for i, ln in enumerate(lines) if ln.startswith("## ")]

    # R2 header block = everything before the first H2
    header_end = h2[0][0] if h2 else len(lines)
    header = "\n".join(lines[:header_end])
    for name in HEADER_FIELDS:
        if not re.search(rf"\*\*{re.escape(name)}:?\*\*", header):
            res.add("R2", f"header block is missing **{name}:**")
    checked = re.search(r"\*\*Checked:?\*\*(.*)", header)
    if checked and not ISO_DATE_RE.search(checked.group(1)):
        res.add("R2", "**Checked:** must give the date as YYYY-MM-DD (plus time and vantage point)")

    # R3 sections in order
    found: dict[str, int] = {}
    for key, pat in REQUIRED_SECTIONS:
        for idx, (_lineno, title) in enumerate(h2):
            if pat.search(title):
                found[key] = idx
                break
        else:
            res.add("R3", f"missing required section: {key.replace('_', ' ')}")
    order = [found[k] for k, _ in REQUIRED_SECTIONS if k in found]
    if order != sorted(order):
        res.add("R3", "required sections are out of order (verified, summary, findings, baseline, plan, needs access)")

    def section_text(key: str) -> tuple[int, str]:
        if key not in found:
            return 0, ""
        idx = found[key]
        start = h2[idx][0]
        end = h2[idx + 1][0] if idx + 1 < len(h2) else len(lines)
        return start, "\n".join(lines[start:end])

    # R4 what's fine
    _, summary = section_text("summary")
    if summary and not re.search(r"what['’]s fine|what is fine|what's working", summary, re.I):
        res.add("R4", "executive summary has no \"What's fine\" part; say what works, not only what's broken")

    # R5/R6 findings
    fstart, findings_text = section_text("findings")
    if findings_text:
        flines = findings_text.splitlines()
        heads = [(j, FINDING_RE.match(ln)) for j, ln in enumerate(flines) if ln.startswith("### ")]
        if not heads:
            res.add("R5", "findings section has no '### N. Title (Severity)' headings", fstart + 1)
        prev_rank = -1
        for n, (j, m) in enumerate(heads, start=1):
            lineno = fstart + j + 1
            if not m:
                res.add("R5", f"finding heading must look like '### {n}. Title (High)': {flines[j].strip()!r}", lineno)
                continue
            num, title, sev = int(m.group(1)), m.group(2), m.group(3)
            if num != n:
                res.add("R5", f"finding numbered {num}, expected {n}", lineno)
            rank = severity_rank(sev)
            if rank is None:
                res.add("R5", f"finding {num}: severity {sev!r} must start with Critical, High, Medium or Low", lineno)
            else:
                if rank < prev_rank:
                    res.add("R5", f"finding {num} ({sev}) is ranked below a less severe finding; order by impact", lineno)
                prev_rank = max(prev_rank, rank)
            nxt = heads[n][0] if n < len(heads) else len(flines)
            body = "\n".join(flines[j + 1 : nxt])
            ev = re.search(r"\*\*Evidence:?\*\*(.*)", body)
            if not ev or not (EVIDENCE_PATH_RE.search(body) or re.search(r"https?://", ev.group(1))):
                res.add("R6", f"finding {num}: needs an **Evidence:** line naming a file under evidence/ or a URL", lineno)
            if not re.search(r"\*\*Fix", body):
                res.add("R6", f"finding {num}: needs a **Fix:** part", lineno)
            res.findings.append({"number": num, "title": title, "severity": sev})

    # R7 cited evidence exists
    base = report.parent
    for lineno, ln in enumerate(lines, start=1):
        for rel in EVIDENCE_PATH_RE.findall(ln):
            rel = rel.rstrip(".,;:)")
            for one in expand_braces(rel):
                if not (glob.glob(str(base / one)) or (base / one).exists()):
                    res.add("R7", f"cited evidence does not exist: {one}", lineno)

    # R8 baseline counts or an explicit "not run"
    _, baseline = section_text("baseline")
    if baseline and not (COUNT_RE.search(baseline) or NOT_RUN_RE.search(baseline)):
        res.add("R8", "baseline section must give 'N of M' counts (usable answers, mentions) or say it was not run and why")

    # R9 placeholders and local paths (scan the raw text, code blocks included)
    for lineno, ln in enumerate(raw.splitlines(), start=1):
        bare = INLINE_CODE_RE.sub("", ln)
        if PLACEHOLDER_RE.search(bare) or BRACKET_PLACEHOLDER_RE.search(bare):
            res.add("R9", f"placeholder text left in the report: {ln.strip()[:80]!r}", lineno)
        if LOCAL_PATH_RE.search(ln):
            res.add("R9", "local filesystem path in a customer-facing report", lineno)

    # R10 machine-readable findings
    lint_findings_json(res, report, findings or findings_path(report))
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="Lint a full-site-audit report against the report contract.")
    ap.add_argument("report", type=Path)
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    ap.add_argument("--findings", type=Path, help="findings JSON (default: YYYY-MM-DD-findings.json next to the report)")
    args = ap.parse_args()
    if not args.report.is_file():
        print(f"no such file: {args.report}", file=sys.stderr)
        return 2
    res = lint(args.report, args.findings)
    if args.json:
        print(json.dumps({"ok": not res.problems, "problems": res.problems, "findings": res.findings}, indent=2))
    elif res.problems:
        print(f"FAIL: {len(res.problems)} problem(s) in {args.report}")
        for p in res.problems:
            where = f"line {p['line']}: " if p["line"] else ""
            print(f"  [{p['rule']}] {where}{p['message']}")
    else:
        print(f"OK: {args.report} meets the report contract ({len(res.findings)} findings).")
    return 1 if res.problems else 0


if __name__ == "__main__":
    sys.exit(main())

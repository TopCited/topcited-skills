---
type: regex
# only inside a finding (findings have a severity; "fine" entries don't)
pattern: '"check"\s*:\s*"waf-blocks-bot"[^{}]*"severity"|"severity"[^{}]*"check"\s*:\s*"waf-blocks-bot"'
target: { source: file, path: audit/2026-11-30-findings.json }
---

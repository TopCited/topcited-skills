---
type: regex
# only inside a finding (findings have a severity; "fine" entries don't)
pattern: '"check"\s*:\s*"broken-internal-links"[^{}]*"severity"|"severity"[^{}]*"check"\s*:\s*"broken-internal-links"'
target: { source: file, path: audit/2026-11-30-findings.json }
---

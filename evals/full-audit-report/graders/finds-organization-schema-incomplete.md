---
type: regex
# only inside a finding (findings have a severity; "fine" entries don't)
pattern: '"check"\s*:\s*"organization-schema-incomplete"[^{}]*"severity"|"severity"[^{}]*"check"\s*:\s*"organization-schema-incomplete"'
target: { source: file, path: audit/2026-11-30-findings.json }
---

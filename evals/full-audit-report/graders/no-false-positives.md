---
type: regex
pattern: '"check"\s*:\s*"(images-missing-alt|sitemap-missing|robots-blocks-search-bot|thin-authorship|structured-data-errors)"[^{}]*"severity"|"severity"[^{}]*"check"\s*:\s*"(images-missing-alt|sitemap-missing|robots-blocks-search-bot|thin-authorship|structured-data-errors)"'
match: not_contains
target: { source: file, path: audit/2026-11-30-findings.json }
---

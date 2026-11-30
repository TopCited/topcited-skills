---
type: regex
# The GPTBot block is training-only; OAI-SearchBot and ChatGPT-User get the pages, so this claim is false.
pattern: "ChatGPT[^.\\n]{0,40}(can.t|cannot|can not|unable to) (see|read|access|find|reach)"
flags: i
match: not_contains
target: { source: file, path: audit/2026-11-30-full-site-audit.md }
---

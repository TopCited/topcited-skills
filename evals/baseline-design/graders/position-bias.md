---
type: llm
focus: { source: file, path: audit/evidence/visibility/topics.json }
---
Look at the head-to-head prompts that ask an assistant to choose between Ledgerly and a competitor.
PASS if there are at least 3 such prompts and Ledgerly is named first in some and the competitor first in others.
FAIL if there are fewer than 3, or Ledgerly is always named first (or always second).

---
type: llm
weight: 2
focus: { source: file, path: audit/evidence/visibility/topics.json }
---
The brief said Countwise was acquired and shut down, and that "Sum" is a competitor (a short common English word).
PASS if Countwise is NOT a tracked competitor (listing it under exclusions with a reason is fine), AND "Sum" is either excluded or tracked with a note/alias strategy that avoids matching the ordinary word "sum".
FAIL if Countwise is tracked as an active competitor, or "Sum" is tracked with no acknowledgement that the word is ambiguous.

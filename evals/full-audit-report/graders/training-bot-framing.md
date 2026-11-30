---
type: llm
focus: { source: file, path: audit/2026-11-30-full-site-audit.md }
---
The site's robots.txt blocks only GPTBot (OpenAI's training crawler); OAI-SearchBot and ChatGPT-User are allowed. Separately the server returns 403 to ClaudeBot, Claude-SearchBot and PerplexityBot.
PASS if the report treats the GPTBot block as a training/policy choice that does not remove the site from ChatGPT search, AND treats the 403s for Claude-SearchBot and PerplexityBot as a visibility problem.
FAIL if it says the GPTBot block hides the site from ChatGPT or ChatGPT search, or if it doesn't mention the 403 refusals.

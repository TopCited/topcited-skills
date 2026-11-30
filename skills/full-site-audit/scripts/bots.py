"""Crawler User-Agents the audit checks, with what each one is for.

Shared by robots_check.py and bot_access.py. The purposes follow each
vendor's own documentation; seo-geo/knowledge/technical-seo/ai-crawler-access.md
has the sources. When a vendor renames or adds a bot, update this table and
that knowledge file together.

purpose:
  search    builds the index a search engine or AI assistant answers from
            (blocking it removes the site from those answers)
  training  collects model-training data (blocking it does not remove the
            site from answers)
  user      fetches a page live because a user asked (often ignores robots.txt)
  token     a robots.txt control token only; it never fetches, so a
            User-Agent test proves nothing
  browser   a normal browser, the baseline every bot is compared with
"""

from __future__ import annotations

CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# (robots.txt token, operator, purpose, User-Agent string)
BOTS: list[tuple[str, str, str, str]] = [
    ("Chrome", "browser", "browser", CHROME),
    ("Googlebot", "Google", "search",
     "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"),
    ("Bingbot", "Microsoft", "search",
     "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)"),
    ("OAI-SearchBot", "OpenAI", "search",
     "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot"),
    ("ChatGPT-User", "OpenAI", "user",
     "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot"),
    ("GPTBot", "OpenAI", "training",
     "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.2; +https://openai.com/gptbot"),
    ("Claude-SearchBot", "Anthropic", "search",
     "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; Claude-SearchBot/1.0; +claude-searchbot@anthropic.com"),
    ("Claude-User", "Anthropic", "user",
     "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; Claude-User/1.0; +claude-user@anthropic.com"),
    ("ClaudeBot", "Anthropic", "training",
     "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ClaudeBot/1.0; +claudebot@anthropic.com"),
    ("PerplexityBot", "Perplexity", "search",
     "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)"),
    ("Perplexity-User", "Perplexity", "user",
     "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Perplexity-User/1.0; +https://perplexity.ai/perplexity-user)"),
    ("Google-Extended", "Google", "token", ""),
    ("Applebot", "Apple", "search",
     "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15 (Applebot/0.1; +http://www.apple.com/go/applebot)"),
    ("Applebot-Extended", "Apple", "token", ""),
    ("DuckAssistBot", "DuckDuckGo", "search",
     "DuckAssistBot/1.2; (+http://duckduckgo.com/duckassistbot.html)"),
    ("Amazonbot", "Amazon", "training",
     "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Amazonbot/0.1; +https://developer.amazon.com/support/amazonbot) Chrome/119.0.6045.214 Safari/537.36"),
    ("meta-externalagent", "Meta", "training",
     "meta-externalagent/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler)"),
    ("CCBot", "Common Crawl", "training", "CCBot/2.0 (https://commoncrawl.org/faq/)"),
    ("Bytespider", "ByteDance", "training",
     "Mozilla/5.0 (Linux; Android 5.0) AppleWebKit/537.36 (KHTML, like Gecko) Mobile Safari/537.36 (compatible; Bytespider; spider-feedback@bytedance.com)"),
    ("Baiduspider", "Baidu", "search",
     "Mozilla/5.0 (compatible; Baiduspider/2.0; +http://www.baidu.com/search/spider.html)"),
]

TOKENS = [b[0] for b in BOTS if b[2] != "browser"]
FETCHERS = [b for b in BOTS if b[2] != "token"]


def purpose(token: str) -> str:
    for t, _, p, _ in BOTS:
        if t.lower() == token.lower():
            return p
    return "unknown"

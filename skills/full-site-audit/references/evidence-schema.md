# Evidence files: what's in them

Field names the report and the graders rely on. Additive changes only; a
breaking change bumps `schema_version`.

## crawl/crawl.jsonl — one JSON object per fetched URL

| Field | Meaning |
|---|---|
| `url`, `found_from` | The URL, and how it was found: a parent URL, `seed:home`, `seed:sitemap`, `seed:probe`, `seed:user` |
| `checked_utc`, `status`, `ms`, `bytes` | When, HTTP status (redirects are not followed), time, body size |
| `content_type`, `headers` | Selected response headers (lowercase): content-type, location, x-robots-tag, cache-control, content-encoding, server, link, HSTS, cf-mitigated … |
| `error` | Present instead of `status` when the fetch failed (DNS, TLS, timeout) |
| `redirect_to` | The resolved Location of a 3xx |
| `is_probe` | True for should-404 / llms.txt / host-variant probes |
| `file` | Raw HTML, gzipped, under `crawl/html/` |
| `lang`, `title[]`, `desc[]`, `robots[]` | `<html lang>`, every `<title>`, meta description, meta robots + googlebot |
| `canonical[]`, `canonical_resolved[]` | Canonical hrefs as written, and resolved against the page URL |
| `hreflang[]`, `og{}` | `{hreflang, href}` alternates; Open Graph properties |
| `h1[]`, `h2[]` | Heading text |
| `word_count`, `cjk_chars`, `text_sample` | Body words (CJK characters count one each), CJK characters, first 3,000 characters |
| `app_shell` | True when the raw HTML has no body text: content arrives by JavaScript |
| `links[]` | `{href, abs, text, rel}`; `abs` is resolved and fragment-free, null for mailto/tel/js |
| `imgs[]` | `{src, alt}` (`alt` null when the attribute is missing) |
| `jsonld[]` | Parsed JSON-LD blocks; `{PARSE_ERROR: true, raw}` when a block doesn't parse |

`crawl-meta.json`: `schema_version`, `start_url`, `hosts`, `started_utc`,
`finished_utc`, `by_status`, `robots` (status, sitemaps named), `sitemaps[]`
(url, status, locs, is_index), `sitemap_truncated`, `args`.

## onpage-summary.json

`homepage` (words, title, h1, description, canonical, internal_links,
app_shell) · `content.empty_shell_urls` · `indexability.noindex`,
`indexability.canonical.{self,other,none,multiple}` ·
`titles|descriptions|h1.{missing,duplicates}` (duplicates are
`{value, urls}`; empty values never group) · `structured_data.{types,
parse_errors, aggregate_ratings, identical_ratings, organizations}` ·
`images.{total, missing_alt}` · `sitemap.{urls, not_200, noindex_in_sitemap,
indexable_not_in_sitemap}` · `links.{broken, linked_redirects}` · `probes` ·
`soft_404.detected` · `llms_txt.<name>.real_file` · `key_urls`.

## json/robots-check.json

Per bot: `bot`, `operator`, `purpose` (search / training / user / token),
`group` (`specific`, `*` or `none`), `homepage_allowed`, `homepage_rule`,
`pages_blocked`, `blocked_examples`, `star_rules_not_inherited`.

## json/bot-access.json

`rows[]`: `url`, `bot`, `purpose`, `status`, `bytes`, `ttfb_s`, `title`,
`sha256`, `challenge`, `cf_mitigated`, `differs_from_browser[]` (reasons).

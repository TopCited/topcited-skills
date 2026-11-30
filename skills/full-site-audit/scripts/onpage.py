#!/usr/bin/env python3
"""Summarize a crawl into the on-page facts an audit report cites.

    python3 onpage.py audit/evidence/crawl --out audit/evidence

Reads crawl.jsonl, crawl-meta.json and sitemap-urls.json from the crawl
folder. Writes, under --out:
  onpage-summary.json   the source of truth (keys documented in references/evidence-schema.md)
  onpage-summary.txt    the same facts for people
  pages.csv             one row per HTML page

Every list is a list of URLs (or small objects), so a report can quote exact
counts and examples. Empty values never form "duplicate" groups.
Stdlib only.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_io import crawl_meta, crawl_records  # noqa: E402

PROBE_404_MARK = "this-page-should-404"


def canon(url: str) -> str:
    """Normalize for comparison the way crawl.py does: lowercase scheme/host, no fragment.
    The path is kept exactly: /a and /a/ are different URLs to search engines."""
    p = urlsplit(url)
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", p.query, ""))


def jsonld_items(blocks: list) -> list[dict]:
    out: list[dict] = []

    def walk(node: object) -> None:
        if isinstance(node, list):
            for n in node:
                walk(n)
        elif isinstance(node, dict):
            if "@graph" in node:
                walk(node["@graph"])
            if "@type" in node:
                out.append(node)
    for b in blocks:
        if not (isinstance(b, dict) and b.get("PARSE_ERROR")):
            walk(b)
    return out


def types_of(item: dict) -> list[str]:
    t = item.get("@type")
    return [str(x) for x in t] if isinstance(t, list) else [str(t)]


def first(xs: list | None) -> str:
    return (xs or [""])[0] or ""


def main() -> int:
    ap = argparse.ArgumentParser(description="Summarize crawl.jsonl into on-page facts.")
    ap.add_argument("crawl_dir")
    ap.add_argument("--out", default=None, help="evidence folder (default: parent of crawl_dir)")
    args = ap.parse_args()
    crawl = Path(args.crawl_dir)
    out = Path(args.out) if args.out else crawl.parent
    out.mkdir(parents=True, exist_ok=True)
    recs = crawl_records(crawl)
    meta = crawl_meta(crawl)
    sitemap = json.loads((crawl / "sitemap-urls.json").read_text(encoding="utf-8")) if (crawl / "sitemap-urls.json").is_file() else []
    sitemap_set = {canon(u) for u in sitemap}
    by_url = {canon(r["url"]): r for r in recs}

    pages = [r for r in recs if r.get("status") == 200 and "title" in r and not r.get("is_probe")]
    probes = [r for r in recs if r.get("is_probe")]

    def noindex(r: dict) -> bool:
        values = " ".join(r.get("robots") or []).lower() + " " + (r.get("headers") or {}).get("x-robots-tag", "").lower()
        tokens = {t.strip() for t in values.replace(";", ",").replace(":", ",").split(",")}
        return "noindex" in values or "none" in tokens

    # inlinks (internal, resolved)
    inlinks: dict[str, set[str]] = defaultdict(set)
    for r in recs:
        for l in r.get("links") or []:
            if l.get("abs"):
                inlinks[canon(l["abs"])].add(r["url"])

    # canonicals
    canon_state: dict[str, list] = {"self": [], "other": [], "none": [], "multiple": []}
    for r in pages:
        cr = r.get("canonical_resolved") or []
        if not cr:
            canon_state["none"].append(r["url"])
        elif len(set(cr)) > 1:
            canon_state["multiple"].append(r["url"])
        elif canon(cr[0]) == canon(r["url"]):
            canon_state["self"].append(r["url"])
        else:
            canon_state["other"].append({"url": r["url"], "canonical": cr[0]})

    def dup_groups(key: str) -> list[dict]:
        groups: dict[str, list[str]] = defaultdict(list)
        for r in pages:
            v = " ".join(first(r.get(key)).split()).lower()
            if v:
                groups[v].append(r["url"])
        return [{"value": first(by_url[canon(urls[0])].get(key)), "urls": urls}
                for v, urls in groups.items() if len(urls) > 1]

    # structured data
    type_counts: Counter = Counter()
    parse_errors, ratings, orgs = [], [], []
    for r in pages:
        blocks = r.get("jsonld") or []
        if any(isinstance(b, dict) and b.get("PARSE_ERROR") for b in blocks):
            parse_errors.append(r["url"])
        for item in jsonld_items(blocks):
            for t in types_of(item):
                type_counts[t] += 1
            ar = item.get("aggregateRating")
            if isinstance(ar, dict):
                ratings.append({"url": r["url"], "ratingValue": ar.get("ratingValue"),
                                "reviewCount": ar.get("reviewCount") or ar.get("ratingCount")})
            if any(t in ("Organization", "Corporation", "LocalBusiness", "OnlineStore") for t in types_of(item)):
                same = item.get("sameAs") or []
                orgs.append({"url": r["url"], "name": item.get("name"),
                             "sameAs": same if isinstance(same, list) else [same]})
    rating_values = Counter((x["ratingValue"], x["reviewCount"]) for x in ratings)

    # images
    imgs_total = sum(len(r.get("imgs") or []) for r in pages)
    missing_alt = [{"url": r["url"], "src": i.get("src")} for r in pages for i in (r.get("imgs") or [])
                   if not (i.get("alt") or "").strip()]

    # broken links and redirects
    broken = []
    for r in recs:
        st = r.get("status")
        srcs = sorted(inlinks.get(canon(r["url"]), set()))
        in_sm = canon(r["url"]) in sitemap_set
        user_seed = r.get("found_from") == "seed:user" and not srcs and not in_sm
        if (st is None or st >= 400) and not r.get("is_probe") and not user_seed:
            broken.append({"url": r["url"], "status": st, "error": r.get("error"),
                           "in_sitemap": canon(r["url"]) in sitemap_set, "linked_from": srcs[:50]})
    linked_redirects = [{"url": r["url"], "status": r["status"], "to": r.get("redirect_to"),
                         "inlinks": len(inlinks.get(canon(r["url"]), set()))}
                        for r in recs if r.get("status") and 300 <= r["status"] < 400 and inlinks.get(canon(r["url"]))]

    # sitemap vs crawl
    sm_not_200 = [{"url": u, "status": by_url[canon(u)].get("status")} for u in sitemap
                  if canon(u) in by_url and by_url[canon(u)].get("status") != 200]
    sm_not_crawled = [u for u in sitemap if canon(u) not in by_url]
    sm_noindex = [r["url"] for r in pages if canon(r["url"]) in sitemap_set and noindex(r)]
    indexable_not_in_sm = [r["url"] for r in pages if canon(r["url"]) not in sitemap_set and not noindex(r)]

    # probes: soft 404 and llms.txt
    probe_rows = [{"url": r["url"], "status": r.get("status"), "title": first(r.get("title")),
                   "words": r.get("word_count"), "redirect_to": r.get("redirect_to"),
                   "app_shell": r.get("app_shell")} for r in probes]
    home_canon = canon(meta["start_url"]) if meta.get("start_url") else None
    soft404 = [p for p in probe_rows if PROBE_404_MARK in p["url"] and (
        p["status"] == 200 or (p["redirect_to"] and canon(p["redirect_to"]) == home_canon))]
    llms = {p["url"].rsplit("/", 1)[-1]: p for p in probe_rows if p["url"].endswith((".txt",))}
    for p in llms.values():
        p["real_file"] = p["status"] == 200 and not p.get("title")  # an HTML shell is not an llms.txt

    empty_shell = [r["url"] for r in pages if r.get("app_shell")]
    home = meta.get("start_url")
    home_rec = by_url.get(canon(home)) if home else None

    summary = {
        "schema_version": 1,
        "site": {"start_url": home, "hosts": meta.get("hosts"),
                 "crawl_window": [meta.get("started_utc"), meta.get("finished_utc")]},
        "records": {"total": len(recs), "by_status": dict(Counter(str(r.get("status", "error")) for r in recs))},
        "html_200_pages": len(pages),
        "homepage": None if not home_rec else {
            "url": home_rec["url"], "status": home_rec.get("status"), "words": home_rec.get("word_count"),
            "title": first(home_rec.get("title")), "h1": home_rec.get("h1") or [],
            "description": first(home_rec.get("desc")), "canonical": home_rec.get("canonical") or [],
            "internal_links": sum(1 for l in home_rec.get("links") or [] if l.get("abs")),
            "app_shell": home_rec.get("app_shell")},
        "content": {"empty_shell_urls": empty_shell},
        "indexability": {"noindex": [r["url"] for r in pages if noindex(r)],
                         "canonical": {k: v for k, v in canon_state.items()}},
        "titles": {"missing": [r["url"] for r in pages if not first(r.get("title")).strip()],
                   "over_60": [r["url"] for r in pages if len(first(r.get("title"))) > 60],
                   "duplicates": dup_groups("title")},
        "descriptions": {"missing": [r["url"] for r in pages if not first(r.get("desc")).strip()],
                         "over_160": [r["url"] for r in pages if len(first(r.get("desc"))) > 160],
                         "duplicates": dup_groups("desc")},
        "h1": {"missing": [r["url"] for r in pages if not r.get("h1")],
               "multiple": [r["url"] for r in pages if len(r.get("h1") or []) > 1],
               "duplicates": dup_groups("h1")},
        "structured_data": {"types": dict(type_counts), "parse_errors": parse_errors,
                            "aggregate_ratings": ratings,
                            "identical_ratings": [{"ratingValue": v, "reviewCount": c, "pages": n}
                                                  for (v, c), n in rating_values.items() if n > 1],
                            "organizations": orgs},
        "images": {"total": imgs_total, "missing_alt": missing_alt},
        "sitemap": {"urls": len(sitemap), "truncated": meta.get("sitemap_truncated", False),
                    "sitemaps": meta.get("sitemaps", []), "not_200": sm_not_200, "not_crawled": sm_not_crawled,
                    "noindex_in_sitemap": sm_noindex,
                    "indexable_not_in_sitemap": indexable_not_in_sm},
        "links": {"broken": broken, "linked_redirects": linked_redirects},
        "probes": probe_rows,
        "soft_404": {"detected": bool(soft404), "probes": soft404},
        "llms_txt": llms,
        "key_urls": list(dict.fromkeys(([home] if home else []) + empty_shell[:3] +
                                       [r["url"] for r in sorted(pages, key=lambda r: -len(inlinks.get(canon(r["url"]), ())))][:4])),
    }
    (out / "onpage-summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")

    with open(out / "pages.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["url", "status", "title", "title_len", "description_len", "h1_count", "h1", "canonical_state",
                    "noindex", "words", "imgs", "imgs_no_alt", "jsonld_types", "in_sitemap", "inlinks", "ms", "bytes"])
        for r in pages:
            cs = next((k for k, v in canon_state.items() for x in v if (x if isinstance(x, str) else x["url"]) == r["url"]), "")
            types = sorted({t for i in jsonld_items(r.get("jsonld") or []) for t in types_of(i)})
            w.writerow([r["url"], r["status"], first(r.get("title")), len(first(r.get("title"))),
                        len(first(r.get("desc"))), len(r.get("h1") or []), first(r.get("h1")), cs,
                        noindex(r), r.get("word_count"), len(r.get("imgs") or []),
                        sum(1 for i in r.get("imgs") or [] if not (i.get("alt") or "").strip()),
                        ";".join(types), canon(r["url"]) in sitemap_set,
                        len(inlinks.get(canon(r["url"]), ())), r.get("ms"), r.get("bytes")])

    s = summary
    L = [f"# on-page summary of {home} (crawl {s['site']['crawl_window'][0]} -> {s['site']['crawl_window'][1]})",
         f"records {s['records']['total']} by status {s['records']['by_status']} | HTML 200 pages {s['html_200_pages']}",
         f"sitemap URLs {s['sitemap']['urls']} (truncated: {s['sitemap']['truncated']}) | not 200: {len(s['sitemap']['not_200'])} "
         f"| noindex in sitemap: {len(sm_noindex)} | indexable pages not in sitemap: {len(indexable_not_in_sm)}"
         + (f" | not crawled (page cap or other host): {len(sm_not_crawled)}" if sm_not_crawled else "")]
    if s["homepage"]:
        h = s["homepage"]
        L.append(f"homepage raw HTML: {h['words']} words, title {h['title']!r}, H1 {h['h1']}, description "
                 f"{'present' if h['description'] else 'MISSING'}, canonical {h['canonical'] or 'MISSING'}, "
                 f"{h['internal_links']} internal links{' -> EMPTY SHELL to non-JS crawlers' if h['app_shell'] else ''}")
    L.append(f"empty shells (0 words in raw HTML): {len(empty_shell)} {empty_shell[:10]}")
    L.append(f"noindex pages: {len(s['indexability']['noindex'])} {s['indexability']['noindex'][:10]}")
    cs = s["indexability"]["canonical"]
    L.append(f"canonical: self {len(cs['self'])}, other {len(cs['other'])}, none {len(cs['none'])}, multiple {len(cs['multiple'])}"
             + (f" | none: {cs['none'][:10]}" if cs["none"] else "") + (f" | other: {cs['other'][:5]}" if cs["other"] else ""))
    for k in ("titles", "descriptions", "h1"):
        d = s[k]
        L.append(f"{k}: missing {len(d['missing'])}, duplicate groups {len(d['duplicates'])}"
                 + "".join(f"\n   dup {g['value']!r}: {g['urls']}" for g in d["duplicates"][:6])
                 + (f"\n   missing: {d['missing'][:10]}" if d["missing"] else ""))
    sd = s["structured_data"]
    L.append(f"JSON-LD types {sd['types']} | parse errors {len(sd['parse_errors'])}")
    if sd["aggregate_ratings"]:
        L.append(f"aggregateRating on {len(sd['aggregate_ratings'])} page(s); identical values: {sd['identical_ratings']}")
    for o in sd["organizations"]:
        L.append(f"Organization {o['name']!r} on {o['url']}: sameAs {o['sameAs'] or 'NONE'}")
    L.append(f"images {s['images']['total']}, missing alt {len(s['images']['missing_alt'])}")
    L.append(f"broken (>=400 or error, excluding probes): {len(broken)}")
    for b in broken[:20]:
        L.append(f"   {b['status']} {b['url']} in_sitemap={b['in_sitemap']} linked_from={b['linked_from'][:3]}")
    L.append(f"internal links pointing at redirects: {len(linked_redirects)} {linked_redirects[:5]}")
    L.append(f"soft 404: {'YES, unknown URLs return 200 or redirect to the homepage' if soft404 else 'no'}")
    L.append("probes:")
    for p in probe_rows:
        L.append(f"   {p['status']} {p['url']} words={p['words']} title={p['title']!r}"
                 + (f" -> {p['redirect_to']}" if p.get("redirect_to") else ""))
    for name, p in llms.items():
        L.append(f"{name}: {'present' if p.get('real_file') else 'not a real file (status ' + str(p['status']) + ', HTML shell or 404)'}")
    L.append(f"key URLs for bot/render checks: {s['key_urls']}")
    (out / "onpage-summary.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())

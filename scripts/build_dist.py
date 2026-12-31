#!/usr/bin/env python3
"""Build dist/ HTML pages, unique OG share images, RSS/Atom feeds, and SHA-256 manifest.

Runs cleanly in GitHub Actions (ubuntu-latest) with ZERO secrets required.
"""
from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import hashlib
import html
import json
import re
import sys
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
QUEUE_DIR = REPO_ROOT / "queue"
TEMPLATE_PATH = REPO_ROOT / "templates" / "article.html"
EXISTING_PAGES_PATH = REPO_ROOT / "data" / "existing-pages.json"
DIST_DIR = REPO_ROOT / "dist"

sys.path.insert(0, str(REPO_ROOT / "og"))
from card import render_og_card  # noqa: E402

SITE_BASE = "https://www.aerostratospheric.com"
INDEXNOW_KEY = "2db3c9258ea4c245499795070dc0c2c2"
INDEXNOW_KEY_LOC = f"{SITE_BASE}/{INDEXNOW_KEY}.txt"

HUB_META = {
    "stratosphere": {
        "label": "Stratosphere & Flight Ops",
        "url": "/stratosphere-engineering-hub.html",
        "feed_title": "Aerostratospheric Stratosphere & Flight Ops Feed",
        "feed_desc": "High altitude balloon flight telemetry, Project Bloom, xStork missions, launch sites, and stratospheric engineering.",
        "search_cat": "Stratosphere",
    },
    "data": {
        "label": "Open Data & Telemetry",
        "url": "/msds-data-hub.html",
        "feed_title": "Aerostratospheric Open Data & UOGW Feed",
        "feed_desc": "Unified Open Global Weather (UOGW), xDataHub, xPlorer, ground weather, and radiation station records.",
        "search_cat": "Open Data",
    },
    "space": {
        "label": "Space Program & Orbital",
        "url": "/space-program.html",
        "feed_title": "Aerostratospheric Space Program Feed",
        "feed_desc": "Space Program roadmaps, xPrototypes concepts, orbital tracking, and near-space pathways.",
        "search_cat": "Space",
    },
    "biologics": {
        "label": "xBioNexus & Astrobiology",
        "url": "/xbionexus-tardigrade-research.html",
        "feed_title": "Aerostratospheric xBioNexus Biologics Feed",
        "feed_desc": "Non-human biologics, tardigrade stratospheric exposure, rotifers, and bio-space flight experiments.",
        "search_cat": "Biologics",
    },
    "stem": {
        "label": "STEM, Academy & Radio",
        "url": "/stem.html",
        "feed_title": "Aerostratospheric STEM, Academy & Ham Radio Feed",
        "feed_desc": "Aerostratospheric Academy, classroom flights, Girl Scouts badges, amateur radio APRS, and Mission Support Command.",
        "search_cat": "STEM",
    },
    "kb": {
        "label": "Knowledge Base & Guides",
        "url": "/contact/knowledgebase.php",
        "feed_title": "Aerostratospheric Knowledge Base & Field Guides Feed",
        "feed_desc": "Technical field guides, engineering references, and Aerostratospheric Knowledge Base briefings.",
        "search_cat": "Guide",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _unquote(s: str) -> str:
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


def parse_front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        raise ValueError("Missing YAML front matter")
    parts = text.split("---", 2)
    if len(parts) < 3:
        raise ValueError("Malformed YAML front matter")
    raw_fm, body = parts[1].strip(), parts[2].strip()
    meta: dict = {}
    current_key: str | None = None
    for line in raw_fm.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        if re.match(r"^\s*-\s+", line) and current_key is not None:
            val = _unquote(re.sub(r"^\s*-\s+", "", line).strip())
            if not isinstance(meta.get(current_key), list):
                meta[current_key] = []
            meta[current_key].append(val)
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            k, v = k.strip(), v.strip()
            current_key = k
            if v == "":
                meta[k] = []
            elif v.startswith("[") and v.endswith("]"):
                inner = v[1:-1].strip()
                meta[k] = [_unquote(x.strip()) for x in inner.split(",") if x.strip()] if inner else []
            elif v.lower() in ("true", "false"):
                meta[k] = v.lower() == "true"
            else:
                meta[k] = _unquote(v)
    return meta, body


def _inline_basic(s: str) -> str:
    s = html.escape(s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
    s = re.sub(r"`([^`]+)`", r'<code class="px-1.5 py-0.5 rounded bg-white/10 text-sky-200 text-sm">\1</code>', s)
    return s


def inline_md(text: str) -> str:
    out = []
    pos = 0
    for m in re.finditer(r"\[([^\]]+)\]\(([^)]+)\)", text):
        out.append(_inline_basic(text[pos:m.start()]))
        label = _inline_basic(m.group(1))
        href = html.escape(m.group(2), quote=True)
        extra = ' target="_blank" rel="noopener noreferrer"' if href.startswith("http") and SITE_BASE not in href else ""
        out.append(f'<a href="{href}"{extra}>{label}</a>')
        pos = m.end()
    out.append(_inline_basic(text[pos:]))
    return "".join(out)


def markdown_to_html(md: str) -> tuple[str, list[dict]]:
    lines = md.splitlines()
    blocks: list[str] = []
    faqs: list[dict] = []
    in_ul = False
    in_faq = False
    sec_num = 0
    cur_q: str | None = None
    cur_a: list[str] = []

    def close_ul():
        nonlocal in_ul
        if in_ul:
            blocks.append("</ul>")
            in_ul = False

    def flush_faq():
        nonlocal cur_q, cur_a
        if cur_q and cur_a:
            ans = " ".join(cur_a).strip()
            faqs.append({"q": cur_q, "a": ans})
            blocks.append(f"<details><summary>{html.escape(cur_q)}</summary><p class='mt-2 mb-0'>{inline_md(ans)}</p></details>")
        cur_q, cur_a = None, []

    for raw in lines:
        line = raw.strip()
        if not line:
            close_ul()
            continue
        if line.startswith("## "):
            close_ul()
            if in_faq:
                flush_faq()
                in_faq = False
            heading = line[3:].strip()
            sec_num += 1
            if heading.lower().startswith("frequently asked"):
                in_faq = True
            blocks.append(f'<section id="sec-{sec_num}"><h2>{html.escape(heading)}</h2>')
            continue
        if line.startswith("### "):
            close_ul()
            heading = line[4:].strip()
            if in_faq:
                flush_faq()
                cur_q = heading
            else:
                blocks.append(f"<h3>{html.escape(heading)}</h3>")
            continue
        if in_faq and cur_q is not None:
            cur_a.append(line)
            continue
        if line.startswith("- "):
            if not in_ul:
                blocks.append("<ul>")
                in_ul = True
            blocks.append(f"<li>{inline_md(line[2:].strip())}</li>")
            continue
        close_ul()
        blocks.append(f"<p>{inline_md(line)}</p>")

    close_ul()
    if in_faq:
        flush_faq()

    joined: list[str] = []
    open_sec = False
    for b in blocks:
        if b.startswith("<section "):
            if open_sec:
                joined.append("</section>")
            open_sec = True
        joined.append(b)
    if open_sec:
        joined.append("</section>")
    return "\n".join(joined), faqs


def load_queue() -> list[dict]:
    items = []
    for p in sorted(QUEUE_DIR.glob("*.md")):
        meta, body = parse_front_matter(p.read_text(encoding="utf-8"))
        meta["_path"] = p
        meta["_body"] = body
        items.append(meta)
    return items


def format_human_date(ymd: str) -> str:
    return dt.date.fromisoformat(ymd).strftime("%B %-d, %Y")


def rfc822_date(ymd: str, hour_utc: int = 13) -> str:
    d = dt.date.fromisoformat(ymd)
    return email.utils.format_datetime(dt.datetime(d.year, d.month, d.day, hour_utc, 0, 0, tzinfo=dt.timezone.utc))


def iso_date(ymd: str, hour_utc: int = 13) -> str:
    return f"{ymd}T{hour_utc:02d}:00:00Z"


def render_article(item: dict, published_titles: dict[str, str], reciprocal_map: dict[str, list[str]], template_str: str) -> str:
    slug = item["slug"]
    title = item["title"]
    desc = item["description"]
    hub = item.get("hub", "kb")
    hub_info = HUB_META.get(hub, HUB_META["kb"])
    pub_date = item["publish_date"]
    hero_img = item.get("hero_image", "/media/launch-reel/launch-sunlit-ascent.webp")
    hero_cap = item.get("hero_caption", title)
    read_time = item.get("read_time", "7 min read")

    body_html, faqs = markdown_to_html(item["_body"])
    graph: list[dict] = [
        {
            "@type": "Article",
            "headline": title,
            "description": desc,
            "image": f"{SITE_BASE}/images/og/{slug}.jpg",
            "datePublished": pub_date,
            "dateModified": pub_date,
            "author": {"@type": "Organization", "name": "Aerostratospheric", "url": f"{SITE_BASE}/"},
            "publisher": {
                "@type": "Organization",
                "name": "Aerostratospheric",
                "url": f"{SITE_BASE}/",
                "logo": {"@type": "ImageObject", "url": f"{SITE_BASE}/aero.svg"},
            },
            "mainEntityOfPage": f"{SITE_BASE}/{slug}.html",
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE_BASE}/"},
                {"@type": "ListItem", "position": 2, "name": hub_info["label"], "item": f"{SITE_BASE}{hub_info['url']}"},
                {"@type": "ListItem", "position": 3, "name": title, "item": f"{SITE_BASE}/{slug}.html"},
            ],
        },
    ]
    if faqs:
        graph.append({
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
                for f in faqs
            ],
        })
    json_ld = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)

    rel_links = [
        f'<li><a href="{hub_info["url"]}">{html.escape(hub_info["label"])}</a></li>',
        '<li><a href="/msds-data-hub.html">Open Data Hub</a></li>',
        '<li><a href="/uogw.html">UOGW Atmospheric Dataset</a></li>',
    ]
    if hub == "space":
        rel_links.append('<li><a href="/space-program.html">Space Program</a></li>')
        rel_links.append('<li><a href="/xprototypes.html">xPrototypes</a></li>')
    seen_hrefs = {hub_info["url"], "/msds-data-hub.html", "/uogw.html"}

    # Forward + reciprocal related links (only link to already-published queue slugs or core site pages)
    candidates = list(item.get("related", [])) + reciprocal_map.get(slug, [])
    for rslug in candidates:
        clean = rslug.lstrip("/").replace(".html", "")
        if clean == slug:
            continue
        if rslug.startswith("/"):
            href = rslug
            lbl = published_titles.get(clean, clean.replace("-", " ").title())
        elif clean in published_titles:
            href = f"/{clean}.html"
            lbl = published_titles[clean]
        else:
            continue
        if href not in seen_hrefs:
            seen_hrefs.add(href)
            rel_links.append(f'<li><a href="{href}">{html.escape(lbl)}</a></li>')

    out = template_str
    for k, v in {
        "{{TITLE_ESC}}": html.escape(title),
        "{{DESCRIPTION_ESC}}": html.escape(desc, quote=True),
        "{{SLUG}}": slug,
        "{{HUB}}": hub,
        "{{HUB_LABEL_ESC}}": html.escape(hub_info["label"]),
        "{{HUB_URL}}": hub_info["url"],
        "{{PUBLISH_DATE_HUMAN}}": format_human_date(pub_date),
        "{{READ_TIME}}": html.escape(read_time),
        "{{HERO_IMAGE}}": html.escape(hero_img, quote=True),
        "{{HERO_CAPTION_ESC}}": html.escape(hero_cap, quote=True),
        "{{BODY_HTML}}": body_html,
        "{{RELATED_LINKS_HTML}}": "\n      ".join(rel_links),
        "{{JSON_LD}}": json_ld,
    }.items():
        out = out.replace(k, v)
    return out


def build_rss_xml(title: str, link: str, self_url: str, description: str, entries: list[dict]) -> str:
    now_rfc = email.utils.format_datetime(dt.datetime.now(dt.timezone.utc))
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "  <channel>",
        f"    <title>{html.escape(title)}</title>",
        f"    <link>{html.escape(link)}</link>",
        f"    <description>{html.escape(description)}</description>",
        "    <language>en-us</language>",
        f"    <lastBuildDate>{now_rfc}</lastBuildDate>",
        f'    <atom:link href="{html.escape(self_url)}" rel="self" type="application/rss+xml"/>',
    ]
    for e in entries:
        lines.extend([
            "    <item>",
            f"      <title>{html.escape(e['title'])}</title>",
            f"      <link>{html.escape(e['url'])}</link>",
            f'      <guid isPermaLink="true">{html.escape(e["url"])}</guid>',
            f"      <pubDate>{rfc822_date(e['date'])}</pubDate>",
            f"      <category>{html.escape(e['category'])}</category>",
            f"      <description>{html.escape(e['description'])}</description>",
            "    </item>",
        ])
    lines.extend(["  </channel>", "</rss>", ""])
    return "\n".join(lines)


def build_atom_xml(title: str, link: str, self_url: str, subtitle: str, entries: list[dict]) -> str:
    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom">',
        f"  <title>{html.escape(title)}</title>",
        f"  <subtitle>{html.escape(subtitle)}</subtitle>",
        f'  <link href="{html.escape(link)}"/>',
        f'  <link href="{html.escape(self_url)}" rel="self" type="application/atom+xml"/>',
        f"  <id>{html.escape(self_url)}</id>",
        f"  <updated>{now_iso}</updated>",
        "  <author><name>Aerostratospheric</name></author>",
    ]
    for e in entries:
        lines.extend([
            "  <entry>",
            f"    <title>{html.escape(e['title'])}</title>",
            f'    <link href="{html.escape(e["url"])}"/>',
            f"    <id>{html.escape(e['url'])}</id>",
            f"    <updated>{iso_date(e['date'])}</updated>",
            f"    <summary>{html.escape(e['description'])}</summary>",
            "  </entry>",
        ])
    lines.extend(["</feed>", ""])
    return "\n".join(lines)


def ping_indexnow(urls: list[str]) -> dict:
    if not urls:
        return {"skipped": True, "count": 0}
    payload = json.dumps({
        "host": "www.aerostratospheric.com",
        "key": INDEXNOW_KEY,
        "keyLocation": INDEXNOW_KEY_LOC,
        "urlList": urls,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return {"status": resp.status, "count": len(urls)}
    except Exception as exc:
        return {"error": str(exc), "count": len(urls)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Build dist/ for pull-based publishing")
    parser.add_argument("--date", default="", help="Target publish date YYYY-MM-DD (default today America/Chicago)")
    parser.add_argument("--ping-indexnow", action="store_true", help="Ping IndexNow for items in dist/manifest.json")
    args = parser.parse_args()

    if args.ping_indexnow:
        mf = DIST_DIR / "manifest.json"
        if not mf.exists():
            print("No dist/manifest.json found")
            return 0
        m = json.loads(mf.read_text(encoding="utf-8"))
        urls = [f"{SITE_BASE}/{a['slug']}.html" for a in m.get("articles", [])[-6:]] + [f"{SITE_BASE}/feed.xml"]
        print("[indexnow]", ping_indexnow(urls))
        return 0

    today_ct = dt.datetime.now(ZoneInfo("America/Chicago")).date().isoformat()
    target_date = args.date.strip() or today_ct

    queue_items = load_queue()
    due_items = [it for it in queue_items if it["publish_date"] <= target_date]
    published_titles = {it["slug"]: it["title"] for it in due_items}

    # Build reciprocal related map across all due items
    reciprocal_map: dict[str, list[str]] = {}
    for it in due_items:
        src = it["slug"]
        for r in it.get("related", []):
            clean = r.lstrip("/").replace(".html", "")
            if clean in published_titles and clean != src:
                reciprocal_map.setdefault(clean, []).append(src)

    template_str = TEMPLATE_PATH.read_text(encoding="utf-8")
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    (DIST_DIR / "images" / "og").mkdir(parents=True, exist_ok=True)
    (DIST_DIR / "feeds").mkdir(parents=True, exist_ok=True)

    manifest_files: list[dict] = []
    manifest_articles: list[dict] = []

    for it in due_items:
        slug = it["slug"]
        hub = it.get("hub", "kb")
        hub_info = HUB_META.get(hub, HUB_META["kb"])

        html_str = render_article(it, published_titles, reciprocal_map, template_str)
        html_path = DIST_DIR / f"{slug}.html"
        html_path.write_text(html_str, encoding="utf-8")
        manifest_files.append({
            "path": f"{slug}.html",
            "type": "article",
            "sha256": sha256_file(html_path),
            "bytes": html_path.stat().st_size,
        })

        og_path = DIST_DIR / "images" / "og" / f"{slug}.jpg"
        if not og_path.exists():
            render_og_card(slug, it["title"], hub_info["label"], it.get("og_motif", "balloon"), og_path)
        manifest_files.append({
            "path": f"images/og/{slug}.jpg",
            "type": "og",
            "sha256": sha256_file(og_path),
            "bytes": og_path.stat().st_size,
        })

        manifest_articles.append({
            "slug": slug,
            "title": it["title"],
            "description": it["description"],
            "hub": hub,
            "hub_label": hub_info["label"],
            "search_cat": hub_info["search_cat"],
            "publish_date": it["publish_date"],
            "tags": it.get("tags", []),
        })

    # Build RSS 2.0 + Atom 1.0 feeds covering BOTH existing site pages and published queue articles
    existing_pages = json.loads(EXISTING_PAGES_PATH.read_text(encoding="utf-8")) if EXISTING_PAGES_PATH.exists() else []
    entries_by_url: dict[str, dict] = {}
    for a in manifest_articles:
        u = f"{SITE_BASE}/{a['slug']}.html"
        h = a["hub"]
        entries_by_url[u] = {
            "title": a["title"],
            "url": u,
            "date": a["publish_date"],
            "category": a["hub_label"],
            "description": a["description"],
            "hubs": [h, "kb"] if h != "kb" else ["kb"],
        }
    for ep in existing_pages:
        u = ep["url"]
        if u not in entries_by_url:
            entries_by_url[u] = ep

    all_entries = sorted(entries_by_url.values(), key=lambda x: (x["date"], x["url"]), reverse=True)

    feed_outputs = [
        ("feed.xml", build_rss_xml(
            "Aerostratospheric | High Altitude Science, Space & Open Data",
            f"{SITE_BASE}/", f"{SITE_BASE}/feed.xml",
            "Daily stratospheric flight science, UOGW open atmospheric data, xBioNexus research, space program briefings, and STEM field guides from Aerostratospheric.",
            all_entries[:60],
        )),
        ("atom.xml", build_atom_xml(
            "Aerostratospheric | High Altitude Science, Space & Open Data",
            f"{SITE_BASE}/", f"{SITE_BASE}/atom.xml",
            "Stratospheric research, open atmospheric datasets, space program updates, and STEM field guides.",
            all_entries[:60],
        )),
    ]
    for hub_key, hmeta in HUB_META.items():
        hub_entries = [e for e in all_entries if hub_key in e.get("hubs", [])][:40]
        feed_outputs.append((
            f"feeds/{hub_key}.xml",
            build_rss_xml(hmeta["feed_title"], f"{SITE_BASE}{hmeta['url']}", f"{SITE_BASE}/feeds/{hub_key}.xml", hmeta["feed_desc"], hub_entries),
        ))

    for rel_path, xml_str in feed_outputs:
        fp = DIST_DIR / rel_path
        fp.write_text(xml_str, encoding="utf-8")
        manifest_files.append({
            "path": rel_path,
            "type": "feed",
            "sha256": sha256_file(fp),
            "bytes": fp.stat().st_size,
        })

    manifest = {
        "version": 1,
        "target_date": target_date,
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "articles": manifest_articles,
        "files": manifest_files,
    }
    (DIST_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    build_log = {
        "target_date": target_date,
        "generated_utc": manifest["generated_utc"],
        "due_articles": len(manifest_articles),
        "total_dist_files": len(manifest_files),
        "slugs": [a["slug"] for a in manifest_articles],
    }
    (DIST_DIR / "build-log.json").write_text(json.dumps(build_log, indent=2), encoding="utf-8")
    print(f"[build_dist] Built {len(manifest_articles)} articles + {len(feed_outputs)} feeds ({len(manifest_files)} files in dist/)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

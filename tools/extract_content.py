#!/usr/bin/env python3
"""
Extracts the real content from the live 10-8video.com into Astro content files.

Why a script and not 131 hand edits: the live site is the content source of
truth. This crawls every URL in the sitemap, strips the shared React chrome,
converts the body to markdown, and writes it into the content collections so the
multi-page build is populated from real copy rather than invented copy.

Outputs
  src/content/blog/<slug>.md           93 posts, frontmatter + markdown
  src/content/deployments/<slug>.md     6 case studies, structured frontmatter
  src/content/pages/<route>.md         31 core pages, typed by `kind`
  tools/content-report.json            per-page counts + staleness triage
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = pathlib.Path(__file__).resolve().parent.parent
ORIGIN = "https://www.10-8video.com"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126 Safari/537.36"

# The live pages all end with this shared promo block. Everything from the first
# matching heading onward is chrome, not page content.
CHROME_MARKERS = (
    "built by experience",
    "quick links",
    "ready to deploy agency-grade systems",
)
SKIP_TAGS = {"script", "style", "noscript", "svg", "form", "template", "iframe", "dialog"}

# Route prefix -> content kind, which selects the Astro layout family.
KIND_RULES: list[tuple[str, str]] = [
    ("/products/", "product"),
    ("/about/company-facts", "facts"),
    ("/about/", "prose"),
    ("/resources/", "resource"),
    ("/compare/", "comparison"),
    ("/solutions/", "comparison"),
    ("/body-cameras/", "comparison"),
    ("/evidence-management/", "comparison"),
    ("/why-no-contracts", "comparison"),
    ("/support/faqs", "faq"),
    ("/support/manuals", "downloads"),
    ("/support/how-to", "prose"),
    ("/support/warranty-form", "form"),
    ("/support", "hub"),
    ("/downloads", "downloads"),
    ("/samples", "samples"),
    ("/testimonials", "testimonials"),
    ("/agency-deployments", "listing"),
    ("/about", "prose"),
    ("/contact", "form"),
    ("/order", "form"),
    ("/upload", "prose"),
    ("/privacy", "legal"),
    ("/terms", "legal"),
    ("/blog", "listing"),
]


def kind_for(route: str) -> str:
    for prefix, kind in KIND_RULES:
        if route.startswith(prefix) or route == prefix:
            return kind
    return "prose"


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as response:
        return response.read().decode("utf-8", "replace")


def inline(node: Tag) -> str:
    """Render inline children to markdown, preserving links and emphasis."""
    out: list[str] = []
    for child in node.children:
        if isinstance(child, NavigableString):
            out.append(str(child))
        elif isinstance(child, Tag):
            name = child.name.lower()
            if name in ("strong", "b"):
                out.append(f"**{inline(child).strip()}**")
            elif name in ("em", "i"):
                out.append(f"*{inline(child).strip()}*")
            elif name == "a":
                href = child.get("href", "")
                text = inline(child).strip()
                if not text:
                    continue
                if href.startswith("/"):
                    href = f"{ORIGIN}{href}"
                elif href.startswith("#"):
                    continue
                out.append(f"[{text}]({href})" if href else text)
            elif name == "br":
                out.append("\n")
            elif name == "img":
                alt = child.get("alt", "").replace("[", "(").replace("]", ")")
                src = child.get("src", "")
                if src.startswith("/_next/image"):
                    src = f"{ORIGIN}{src}"
                if src:
                    out.append(f"\n\n![{alt}]({src})\n\n")
            elif name in SKIP_TAGS:
                continue
            else:
                out.append(inline(child))
    text = "".join(out)
    return re.sub(r"[ \t]+", " ", text)


def is_chrome(tag: Tag) -> bool:
    text = tag.get_text(" ", strip=True).lower()
    return any(text.startswith(marker) or marker in text[:60] for marker in CHROME_MARKERS)


def to_markdown(container: Tag) -> str:
    lines: list[str] = []
    seen_h1 = False
    stopped = False

    def walk(node: Tag) -> None:
        nonlocal seen_h1, stopped
        for child in node.children:
            if stopped:
                return
            if isinstance(child, NavigableString):
                continue
            if not isinstance(child, Tag):
                continue
            name = child.name.lower()
            if name in SKIP_TAGS:
                continue
            if name in ("h1", "h2", "h3", "h4"):
                text = inline(child).strip()
                if not text:
                    continue
                if name == "h1":
                    if seen_h1:
                        continue
                    seen_h1 = True
                    continue
                if is_chrome(child):
                    stopped = True
                    return
                lines.append("")
                lines.append(("#" * int(name[1]) + " " + text).strip())
                lines.append("")
                continue
            if name == "p":
                text = inline(child).strip()
                if text:
                    lines.append("")
                    lines.append(text)
                    lines.append("")
                continue
            if name in ("ul", "ol"):
                lines.append("")
                for index, item in enumerate(child.find_all("li", recursive=False), start=1):
                    text = inline(item).strip().replace("\n", " ")
                    if not text:
                        continue
                    bullet = f"{index}." if name == "ol" else "-"
                    lines.append(f"{bullet} {text}")
                lines.append("")
                continue
            if name == "table":
                rows = []
                for tr in child.find_all("tr"):
                    cells = [
                        re.sub(r"\s+", " ", inline(cell)).strip()
                        for cell in tr.find_all(["th", "td"], recursive=False)
                    ]
                    if any(cells):
                        rows.append(cells)
                if rows:
                    width = max(len(r) for r in rows)
                    rows = [r + [""] * (width - len(r)) for r in rows]
                    lines.append("")
                    lines.append("| " + " | ".join(rows[0]) + " |")
                    lines.append("|" + "|".join([" --- "] * width) + "|")
                    for row in rows[1:]:
                        lines.append("| " + " | ".join(row) + " |")
                    lines.append("")
                continue
            if name == "img":
                alt = child.get("alt", "")
                src = child.get("src", "")
                if src.startswith("/_next/image"):
                    src = f"{ORIGIN}{src}"
                if src:
                    lines.append("")
                    lines.append(f"![{alt}]({src})")
                    lines.append("")
                continue
            if is_chrome(child):
                stopped = True
                return
            walk(child)

    walk(container)
    body = "\n".join(lines)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return body


def extract(url: str) -> dict:
    route = url.replace(ORIGIN, "") or "/"
    html = fetch(url)
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(list(SKIP_TAGS)):
        tag.decompose()

    title = (soup.title.string or "").strip() if soup.title else ""
    title = re.split(r"\s*[|]\s*10-8 Video", title)[0].strip() or title
    description_tag = soup.find("meta", attrs={"name": "description"})
    description = description_tag.get("content", "").strip() if description_tag else ""

    main = soup.find("main") or soup.body
    heading = main.find("h1") if main else None
    h1 = re.sub(r"\s+", " ", heading.get_text(" ", strip=True)) if heading else title

    body = to_markdown(main) if main else ""

    # Internal links become site-relative so the built site stays self-contained.
    body = body.replace(ORIGIN, "")

    images = [
        img.get("src", "") for img in (main.find_all("img") if main else [])
        if img.get("src") and "px.ads.linkedin" not in img.get("src", "")
    ]

    words = len(re.findall(r"\S+", re.sub(r"[#*\[\]()|!]", " ", body)))
    years = sorted({int(y) for y in re.findall(r"\b(20[0-2][0-9])\b", body)})

    return {
        "route": route,
        "url": url,
        "title": h1,
        "metaTitle": title,
        "description": description,
        "body": body,
        "images": images,
        "words": words,
        "years": years,
    }


def yaml_safe(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip() + '"'


def main() -> int:
    sitemap = fetch(f"{ORIGIN}/sitemap.xml")
    urls = re.findall(r"<loc>(.*?)</loc>", sitemap)
    print(f"crawling {len(urls)} urls")

    with ThreadPoolExecutor(max_workers=10) as pool:
        pages = list(pool.map(lambda u: extract(u), urls))

    for target in ("blog", "deployments", "pages"):
        (ROOT / "src" / "content" / target).mkdir(parents=True, exist_ok=True)

    report = {"total": len(pages), "groups": {}, "stale": [], "empty": []}

    for page in pages:
        route = page["route"]
        slug = route.strip("/").split("/")[-1]
        if not slug:
            continue

        if route.startswith("/blog/") and route != "/blog":
            years = page["years"]
            stale = bool(years) and max(years) <= 2021
            # Dates are not exposed on the live post pages; anchor the ordering
            # to the most recent year the post references.
            date = f"{max(years) if years else 2019}-01-01"
            fm = [
                "---",
                f"title: {yaml_safe(page['title'])}",
                f"description: {yaml_safe(page['description'])}",
                f"slug: {yaml_safe(slug)}",
                f"date: {date}",
                f"tags: [{', '.join(json.dumps(t) for t in (['legacy'] + (['stale'] if stale else [])))}]",
                f"noindex: {'true' if stale else 'false'}",
                "---",
                "",
                page["body"],
                "",
            ]
            (ROOT / "src/content/blog" / f"{slug}.md").write_text("\n".join(fm))
            report["groups"].setdefault("blog", []).append(slug)
            if stale:
                report["stale"].append({"slug": slug, "title": page["title"], "years": years})
            continue

        if route.startswith("/agency-deployments/") and route != "/agency-deployments":
            fm = [
                "---",
                f"title: {yaml_safe(page['title'])}",
                f"agency: {yaml_safe(page['title'])}",
                f"state: \"\"",
                f"description: {yaml_safe(page['description'])}",
                f"slug: {yaml_safe(slug)}",
                "date: 2026-01-01",
                "---",
                "",
                page["body"],
                "",
            ]
            (ROOT / "src/content/deployments" / f"{slug}.md").write_text("\n".join(fm))
            report["groups"].setdefault("deployments", []).append(slug)
            continue

        if route in ("/blog", "/agency-deployments"):
            continue

        kind = kind_for(route)
        if not page["body"]:
            report["empty"].append(route)
        fm = [
            "---",
            f"route: {yaml_safe(route)}",
            f"kind: {kind}",
            f"title: {yaml_safe(page['title'])}",
            f"description: {yaml_safe(page['description'])}",
            f"words: {page['words']}",
            "---",
            "",
            page["body"],
            "",
        ]
        name = route.strip("/").replace("/", "-")
        (ROOT / "src/content/pages" / f"{name}.md").write_text("\n".join(fm))
        report["groups"].setdefault(kind, []).append(route)

    (ROOT / "tools" / "content-report.json").write_text(json.dumps(report, indent=2) + "\n")

    print("\n--- written ---")
    for group, items in sorted(report["groups"].items()):
        print(f"  {group:<16} {len(items)}")
    print(f"\nempty bodies: {len(report['empty'])}")
    for route in report["empty"]:
        print(f"   {route}")
    print(f"\nstale (pre-2022) posts flagged noindex: {len(report['stale'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

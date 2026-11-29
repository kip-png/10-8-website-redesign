#!/usr/bin/env python3
"""
10-8 Video — launch-readiness audit harness.

Runs against the built Astro site (dist/) and scores every .html file against
the 20-item launch checklist derived from the live-site audit
"10-8 Website — Launch Readiness Audit 2026-09-14".

Usage (from the site/ directory):
    python3 tests/audit_check.py

Exits non-zero if ANY check fails. Writes machine-readable results to
tests/audit-report.json.

Standard library only. Truthful by construction: dimension checks read the
real PNG bytes rather than trusting HTML attributes, and the tracker check
only inspects real element src/href attributes (config strings inside an
inline consent script are legitimate and must not trip it).
"""

import html
import json
import os
import re
import struct
import sys
from html.parser import HTMLParser
from urllib.parse import unquote, urlparse

SITE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(SITE_ROOT, "dist")
REPORT_PATH = os.path.join(SITE_ROOT, "tests", "audit-report.json")

SITE_HOSTS = {"www.10-8video.com", "10-8video.com"}

TRACKER_DOMAINS = [
    "googletagmanager.com",
    "px.ads.linkedin.com",
    "snapshot.leadintel",
    "zohopagesense",
    "chatbase",
]

BRAND_FILES = [
    "favicon.ico",
    "icon.svg",
    "apple-touch-icon.png",
    "icon-192.png",
    "icon-512.png",
    "site.webmanifest",
    "robots.txt",
    "sitemap.xml",
]

OG_FIELDS = ["og:title", "og:description", "og:image", "og:url", "og:type", "og:site_name"]
TW_FIELDS = ["twitter:card", "twitter:title", "twitter:description", "twitter:image"]

# ---------------------------------------------------------------------------
# HTML parsing
# ---------------------------------------------------------------------------


class PageParser(HTMLParser):
    """Collects exactly the signals the checklist needs."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None
        self._in_title = False
        self._title_buf = []
        self.h1_count = 0
        self.metas = []          # (name_attr_or_None, property_attr_or_None, content)
        self.links = []          # (rel, href)
        self.anchors = []        # href
        self.imgs = []           # alt value or None
        self.classes = []        # all class attribute strings
        self.resource_refs = []  # (tag, url) for script[src], link[href], iframe[src]

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
            self._title_buf = []
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "meta":
            self.metas.append((a.get("name"), a.get("property"), a.get("content")))
        elif tag == "link":
            self.links.append((a.get("rel"), a.get("href")))
            if a.get("href"):
                self.resource_refs.append(("link", a["href"]))
        elif tag == "a":
            self.anchors.append(a.get("href"))
        elif tag == "img":
            self.imgs.append(a.get("alt"))
        elif tag == "script":
            if a.get("src"):
                self.resource_refs.append(("script", a["src"]))
        elif tag == "iframe":
            if a.get("src"):
                self.resource_refs.append(("iframe", a["src"]))
        if a.get("class"):
            self.classes.append(a["class"])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag == "title":
            self._in_title = False

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self._title_buf.append(data)

    def close(self):
        super().close()
        if self._title_buf:
            self.title = "".join(self._title_buf).strip()


def parse_page(raw):
    p = PageParser()
    p.feed(raw)
    p.close()
    return p


# ---------------------------------------------------------------------------
# Page model
# ---------------------------------------------------------------------------


class Page:
    def __init__(self, path):
        self.path = path                                  # absolute path on disk
        self.rel = os.path.relpath(path, DIST).replace(os.sep, "/")
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            self.raw = fh.read()
        self.p = parse_page(self.raw)
        self.title = html.unescape(self.p.title) if self.p.title else None

        self.meta_name = {}
        self.meta_property = {}
        self.robots = []
        for name, prop, content in self.p.metas:
            if name:
                key = name.strip().lower()
                self.meta_name.setdefault(key, []).append(content or "")
                if key == "robots":
                    self.robots.append(content or "")
            if prop:
                self.meta_property.setdefault(prop.strip().lower(), []).append(content or "")

        self.canonical = None
        for rel, href in self.p.links:
            if rel and "canonical" in rel.lower().split():
                self.canonical = href

        self.og = {k: (self.meta_property.get(k) or [None])[0] for k in OG_FIELDS}
        self.tw = {k: (self.meta_name.get(k) or [None])[0] for k in TW_FIELDS}


def first_offenders(items, n=3):
    return list(items)[:n]


def url_to_dist_path(url):
    """Map an absolute or root-relative URL to a path inside dist/. None if external."""
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.scheme in ("http", "https"):
        if parsed.hostname not in SITE_HOSTS:
            return None
        return unquote(parsed.path) or "/"
    if url.startswith("/"):
        return unquote(urlparse(url).path)
    # bare relative — treat against site root for og images
    return "/" + unquote(url.split("?")[0].split("#")[0].lstrip("/"))


def resolve_dist(path):
    """Resolve a root-relative URL path to a real file inside dist/."""
    if path is None:
        return None
    clean = path.split("?")[0].split("#")[0]
    if not clean.startswith("/"):
        return None
    rel = clean.lstrip("/")
    candidates = []
    if rel == "":
        candidates.append(os.path.join(DIST, "index.html"))
    else:
        candidates.append(os.path.join(DIST, rel))
        if not rel.endswith(".html"):
            candidates.append(os.path.join(DIST, rel + ".html"))
        candidates.append(os.path.join(DIST, rel, "index.html"))
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def png_dimensions(path):
    """Read true width/height from the PNG IHDR. Returns (w, h) or None."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(24)
    except OSError:
        return None
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    w, h = struct.unpack(">II", head[16:24])
    return (w, h)


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def run_checks(pages):
    """Returns (results, total_pages). Each result: name, passed, failures."""
    results = []

    def add(name, failures):
        results.append({"check": name, "passed": not failures, "failures": failures})

    # 1. exactly one <h1>
    f = []
    for pg in pages:
        if pg.p.h1_count != 1:
            f.append({"page": pg.rel, "detail": "%d <h1> elements" % pg.p.h1_count})
    add("01. exactly one <h1> per page", f)

    # 2. title present, non-empty, unique
    f = []
    titles = {}
    for pg in pages:
        if not pg.title:
            f.append({"page": pg.rel, "detail": "missing or empty <title>"})
        else:
            titles.setdefault(pg.title, []).append(pg.rel)
    for title, plist in titles.items():
        if len(plist) > 1:
            for rel in plist:
                f.append({"page": rel, "detail": "duplicate title: %r" % title})
    add("02. <title> present, non-empty, unique site-wide", f)

    # 3. title is not the homepage title on any other page
    f = []
    home = next((pg for pg in pages if pg.rel == "index.html"), None)
    if home is None:
        f.append({"page": "(dist)", "detail": "dist/index.html not found"})
    elif home.title:
        for pg in pages:
            if pg.rel != "index.html" and pg.title == home.title:
                f.append({"page": pg.rel, "detail": "reuses homepage title: %r" % pg.title})
    add("03. no non-home page reuses the homepage title", f)

    # 4. meta description present, non-empty, unique
    f = []
    descs = {}
    for pg in pages:
        d = (pg.meta_name.get("description") or [None])[0]
        if not d or not d.strip():
            f.append({"page": pg.rel, "detail": "missing or empty meta description"})
        else:
            descs.setdefault(d.strip(), []).append(pg.rel)
    for d, plist in descs.items():
        if len(plist) > 1:
            for rel in plist:
                f.append({"page": rel, "detail": "duplicate meta description"})
    add("04. meta description present, non-empty, unique", f)

    # 5. canonical present and absolute
    f = []
    for pg in pages:
        c = pg.canonical
        if not c:
            f.append({"page": pg.rel, "detail": "missing rel=canonical"})
        elif not c.startswith("https://www.10-8video.com"):
            f.append({"page": pg.rel, "detail": "canonical not absolute on site domain: %r" % c})
    add("05. canonical present and absolute on https://www.10-8video.com", f)

    # 6. exactly one robots meta, not self-contradictory
    f = []
    for pg in pages:
        metas = pg.robots
        if len(metas) != 1:
            f.append({"page": pg.rel, "detail": "%d robots metas: %r" % (len(metas), metas)})
            continue
        tokens = {t.strip().lower() for t in re.split(r"[,\s]+", metas[0]) if t.strip()}
        if "noindex" in tokens and "index" in tokens:
            f.append({"page": pg.rel, "detail": "self-contradictory robots: %r" % metas[0]})
    add("06. exactly one non-contradictory <meta name=robots>", f)

    # 7. Open Graph set
    f = []
    for pg in pages:
        missing = [k for k in OG_FIELDS if not pg.og.get(k)]
        if missing:
            f.append({"page": pg.rel, "detail": "missing og: %s" % ", ".join(missing)})
    add("07. complete Open Graph set", f)

    # 8. Twitter card set
    f = []
    for pg in pages:
        missing = [k for k in TW_FIELDS if not pg.tw.get(k)]
        if missing:
            f.append({"page": pg.rel, "detail": "missing twitter: %s" % ", ".join(missing)})
    add("08. complete twitter:card set", f)

    # 9. og:image / twitter:image resolve to a real file in dist/
    f = []
    for pg in pages:
        for label, url in (("og:image", pg.og.get("og:image")), ("twitter:image", pg.tw.get("twitter:image"))):
            if not url:
                continue
            p = url_to_dist_path(url)
            if p is None:
                f.append({"page": pg.rel, "detail": "%s is off-site: %r" % (label, url)})
            elif resolve_dist(p) is None:
                f.append({"page": pg.rel, "detail": "%s missing from dist: %r" % (label, url)})
    add("09. og:image / twitter:image resolve to real files in dist/", f)

    # 10. every referenced og:image is exactly 1200x630 (true PNG header)
    f = []
    dim_cache = {}
    for pg in pages:
        url = pg.og.get("og:image")
        if not url:
            continue
        p = url_to_dist_path(url)
        target = resolve_dist(p) if p else None
        if target is None:
            continue  # already reported by check 9
        if target not in dim_cache:
            dim_cache[target] = png_dimensions(target)
        dims = dim_cache[target]
        if dims is None:
            f.append({"page": pg.rel, "detail": "%s is not a readable PNG: %r" % (url, os.path.basename(target))})
        elif dims != (1200, 630):
            f.append({"page": pg.rel, "detail": "%s is %dx%d, not 1200x630" % (url, dims[0], dims[1])})
    add("10. referenced og:image is exactly 1200x630 (real PNG bytes)", f)

    # 11. html lang
    f = []
    lang_re = re.compile(r"<html\b[^>]*\blang\s*=\s*(['\"])(.*?)\1", re.I | re.S)
    for pg in pages:
        m = lang_re.search(pg.raw)
        if not m or not m.group(2).strip():
            f.append({"page": pg.rel, "detail": '<html lang="..."> missing or empty'})
    add('11. <html lang="..."> present', f)

    # 12. every img has non-empty alt
    f = []
    for pg in pages:
        bad = sum(1 for alt in pg.p.imgs if alt is None or alt.strip() == "")
        if bad:
            f.append({"page": pg.rel, "detail": "%d <img> without non-empty alt" % bad})
    add("12. every <img> has a non-empty alt attribute", f)

    # 13. no remote Next.js image optimiser references
    f = []
    for pg in pages:
        n = pg.raw.count("/_next/image")
        if n:
            f.append({"page": pg.rel, "detail": "%d occurrence(s) of /_next/image" % n})
    add("13. no /_next/image remote optimiser references", f)

    # 14. no eager third-party tracker elements in served HTML
    f = []
    for pg in pages:
        hits = []
        for tag, url in pg.p.resource_refs:
            low = url.lower()
            for dom in TRACKER_DOMAINS:
                if dom in low:
                    hits.append("<%s> -> %s" % (tag, url))
                    break
        if hits:
            f.append({"page": pg.rel, "detail": "; ".join(hits[:3])})
    add("14. no eager third-party tracker script/link/iframe tags", f)

    # 15. sticky mobile CTA exists
    f = []
    for pg in pages:
        if not any("sticky-cta" in c for c in pg.p.classes):
            f.append({"page": pg.rel, "detail": 'no element with class "sticky-cta"'})
    add('15. sticky mobile CTA element (class "sticky-cta") present', f)

    # 16. no "Content placeholder"
    f = []
    for pg in pages:
        if "Content placeholder" in pg.raw:
            f.append({"page": pg.rel, "detail": 'contains literal "Content placeholder"'})
    add('16. no "Content placeholder" text', f)

    # 17. no "currently under development"
    f = []
    for pg in pages:
        if "currently under development" in pg.raw:
            f.append({"page": pg.rel, "detail": 'contains "currently under development"'})
    add('17. no "currently under development" text', f)

    # 18. no empty / "#" / javascript: hrefs
    f = []
    for pg in pages:
        bad = []
        for href in pg.p.anchors:
            if href is None:
                continue
            h = href.strip()
            if h in ("", "#", "javascript:", "javascript:void(0)", "javascript:void(0);"):
                bad.append(repr(h))
        if bad:
            f.append({"page": pg.rel, "detail": "empty/placeholder hrefs: %s" % ", ".join(sorted(set(bad)))})
    add('18. no empty, "#", or javascript: links', f)

    # 19. internal link integrity
    f = []
    for pg in pages:
        bad = []
        seen = set()
        for href in pg.p.anchors:
            if not href:
                continue
            h = href.strip()
            if h.startswith("/") and not h.startswith("//"):
                if resolve_dist(h) is None:
                    key = h.split("#")[0]
                    if key not in seen:
                        seen.add(key)
                        bad.append(h)
        if bad:
            f.append({"page": pg.rel, "detail": "dangling internal links: %s" % ", ".join(bad[:5])})
    add("19. internal link integrity (every /href resolves in dist/)", f)

    # 20. brand / favicon asset set exists in dist
    f = []
    for name in BRAND_FILES:
        if not os.path.isfile(os.path.join(DIST, name)):
            f.append({"page": "(dist)", "detail": "missing %s" % name})
    add("20. favicon/brand asset set present in dist/", f)

    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    if not os.path.isdir(DIST):
        print("ERROR: dist/ not found at %s — run `npx astro build` first." % DIST, file=sys.stderr)
        return 2

    html_files = []
    for root, _dirs, files in os.walk(DIST):
        for name in files:
            if name.lower().endswith(".html"):
                html_files.append(os.path.join(root, name))
    html_files.sort()

    if not html_files:
        print("ERROR: no .html files found under %s" % DIST, file=sys.stderr)
        return 2

    pages = [Page(p) for p in html_files]
    results = run_checks(pages)

    failed = [r for r in results if not r["passed"]]
    passed = [r for r in results if r["passed"]]

    # Worst offender: pages appearing in the most failed checks.
    tally = {}
    for r in failed:
        for item in r["failures"]:
            tally[item["page"]] = tally.get(item["page"], 0) + 1
    worst = max(tally.items(), key=lambda kv: (kv[1], kv[0])) if tally else None

    report = {
        "generated_by": "tests/audit_check.py",
        "dist": DIST,
        "totals": {
            "pages_checked": len(pages),
            "checks_total": len(results),
            "checks_passed": len(passed),
            "checks_failed": len(failed),
        },
        "worst_offender": ({"page": worst[0], "failed_checks": worst[1]} if worst else None),
        "checks": [
            {
                "check": r["check"],
                "status": "pass" if r["passed"] else "fail",
                "pages_failing": len({i["page"] for i in r["failures"]}),
                "first_offenders": first_offenders(r["failures"], 3),
            }
            for r in results
        ],
    }

    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    # Compact console summary.
    print("10-8 Video — launch-readiness audit")
    print("dist: %s" % DIST)
    print("pages checked: %d" % len(pages))
    print("-" * 72)
    for r in results:
        status = "PASS" if r["passed"] else "FAIL"
        npages = len({i["page"] for i in r["failures"]})
        line = "[%s] %s" % (status, r["check"])
        if r["failures"]:
            line += "  — %d page(s)" % npages
        print(line)
        for item in first_offenders(r["failures"], 3):
            print("        %s: %s" % (item["page"], item["detail"]))
    print("-" * 72)
    print("checks passed: %d / %d" % (len(passed), len(results)))
    print("checks failed: %d" % len(failed))
    if worst:
        print("worst offender: %s (%d failed checks)" % (worst[0], worst[1]))
    print("report: %s" % REPORT_PATH)

    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())

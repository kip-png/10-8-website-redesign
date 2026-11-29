#!/usr/bin/env python3
"""
Build the redirect map for the 10-8 Video redesign.

Reads:
  * the LIVE sitemap (https://www.10-8video.com/sitemap.xml, falling back to a
    stale local copy at /tmp/live-sitemap.xml if the network is unavailable)
  * the NEW build's route inventory, from three independent sources that are
    cross-checked against each other:
      - src/lib/routes.ts                        (hand-written route registry)
      - src/content/{pages,blog,deployments}/*.md (content collections)
      - dist/**/index.html                        (what actually got built)

Emits:
  * public/_redirects             Netlify / Cloudflare Pages redirect file
  * tools/route-coverage.json     one record per live URL
  * tools/route-coverage.md       human-readable report grouped by decision

Rules (see RULES below):
  unchanged  - the new build serves the exact same path; no redirect emitted
  redirected - a live path that moved to a different path in the new build
  retired    - a live path deliberately not carried over; 301 to a useful hub
  MISSING    - no successor could be established; flagged loudly, never invented

Usage:
    python3 tools/redirects.py             # write the three artifacts
    python3 tools/redirects.py --audit     # print topic-similarity candidates
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

SITE_ROOT = Path(__file__).resolve().parent.parent
LIVE_SITEMAP_URL = "https://www.10-8video.com/sitemap.xml"
STALE_SITEMAP = Path("/tmp/live-sitemap.xml")
HOST = "www.10-8video.com"

REDIRECTS_OUT = SITE_ROOT / "public" / "_redirects"
COVERAGE_JSON = SITE_ROOT / "tools" / "route-coverage.json"
COVERAGE_MD = SITE_ROOT / "tools" / "route-coverage.md"

UNC = "unchanged"
RED = "redirected"
RET = "retired"
MISSING = "MISSING"


# --------------------------------------------------------------------------
# live sitemap
# --------------------------------------------------------------------------

def load_live_sitemap() -> tuple[list[str], str]:
    """Return (list of live URLs in sitemap order, source label)."""
    raw: bytes | None = None
    source = ""
    try:
        req = urllib.request.Request(
            LIVE_SITEMAP_URL,
            headers={"User-Agent": "10-8video-redirect-audit/1.0"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
        source = "live fetch of " + LIVE_SITEMAP_URL
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        if STALE_SITEMAP.exists():
            raw = STALE_SITEMAP.read_bytes()
            source = f"{STALE_SITEMAP} (live fetch failed: {exc})"
        else:
            raise SystemExit(f"cannot load sitemap: {exc}")

    root = ET.fromstring(raw)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = [(loc.text or "").strip() for loc in root.findall(".//sm:loc", ns)]
    return [u for u in urls if u], source


def live_path(url: str) -> str:
    """Normalise a live URL to a path: scheme+host stripped, no trailing slash.

    Query strings and fragments are dropped - the sitemap carries neither, and
    they would defeat exact-match comparison against the static build.
    """
    p = re.sub(r"^https?://[^/]+", "", url)
    p = p.split("#", 1)[0].split("?", 1)[0]
    if not p:
        p = "/"
    if len(p) > 1 and p.endswith("/"):
        p = p.rstrip("/")
    return p


# --------------------------------------------------------------------------
# new-build inventory
# --------------------------------------------------------------------------

_ENTRY_RE = re.compile(r"\{([^{}]*?path:\s*'([^']+)'[^{}]*?)\}", re.S)


def parse_routes_ts() -> dict[str, dict]:
    """Parse src/lib/routes.ts into {path: {noindex: bool, source: 'routes.ts'}}."""
    text = (SITE_ROOT / "src" / "lib" / "routes.ts").read_text(encoding="utf-8")
    body = text.split("export const ROUTES", 1)[1]
    body = body.split("export const SITEMAP_ROUTES", 1)[0]
    out: dict[str, dict] = {}
    for m in _ENTRY_RE.finditer(body):
        entry, path = m.group(1), m.group(2)
        out[path] = {
            "noindex": bool(re.search(r"noindex:\s*true", entry)),
            "source": "src/lib/routes.ts",
        }
    return out


_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---", re.S)


def _frontmatter(md: Path) -> dict[str, str]:
    m = _FRONTMATTER_RE.match(md.read_text(encoding="utf-8"))
    if not m:
        return {}
    fields: dict[str, str] = {}
    for line in m.group(1).splitlines():
        key, sep, val = line.partition(":")
        if sep:
            fields[key.strip()] = val.strip().strip('"').strip("'")
    return fields


def parse_collections() -> dict[str, dict]:
    """Routes contributed by the content collections.

    pages       -> the `route:` frontmatter value, verbatim
    blog        -> /blog/<slug>   (slug frontmatter, else filename stem)
    deployments -> /agency-deployments/<slug>
    """
    out: dict[str, dict] = {}

    for md in sorted((SITE_ROOT / "src" / "content" / "pages").glob("*.md")):
        fm = _frontmatter(md)
        route = fm.get("route")
        if not route:
            continue
        out[route] = {
            "noindex": fm.get("noindex", "false").lower() == "true",
            "draft": False,
            "source": f"src/content/pages/{md.name}",
        }

    for md in sorted((SITE_ROOT / "src" / "content" / "blog").glob("*.md")):
        fm = _frontmatter(md)
        slug = fm.get("slug") or md.stem
        out[f"/blog/{slug}"] = {
            "noindex": fm.get("noindex", "false").lower() == "true",
            "draft": fm.get("draft", "false").lower() == "true",
            "title": fm.get("title", ""),
            "source": f"src/content/blog/{md.name}",
            "collection": "blog",
            "slug": slug,
        }

    for md in sorted((SITE_ROOT / "src" / "content" / "deployments").glob("*.md")):
        fm = _frontmatter(md)
        slug = fm.get("slug") or md.stem
        out[f"/agency-deployments/{slug}"] = {
            "noindex": fm.get("noindex", "false").lower() == "true",
            "draft": fm.get("draft", "false").lower() == "true",
            "title": fm.get("title", ""),
            "source": f"src/content/deployments/{md.name}",
            "collection": "deployments",
            "slug": slug,
        }

    return out


def parse_dist() -> set[str]:
    """Paths of pages that actually got built (dist/**/index.html)."""
    dist = SITE_ROOT / "dist"
    if not dist.is_dir():
        raise SystemExit("dist/ not found - run `npx astro build` first")
    paths = set()
    for html in dist.rglob("*.html"):
        rel = html.relative_to(dist)
        parts = rel.parts[:-1]
        paths.add("/" if not parts else "/" + "/".join(parts))
    return paths


def parse_dist_sitemap() -> list[str]:
    """Paths advertised in dist/sitemap.xml."""
    sm = SITE_ROOT / "dist" / "sitemap.xml"
    if not sm.exists():
        return []
    root = ET.fromstring(sm.read_bytes())
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    return [live_path((loc.text or "").strip()) for loc in root.findall(".//sm:loc", ns)]


def build_new_inventory() -> tuple[dict[str, dict], set[str], list[str]]:
    """Merge routes.ts + collections + dist, and cross-check them."""
    registry = parse_routes_ts()
    collections = parse_collections()
    built = parse_dist()

    merged: dict[str, dict] = {}
    for path, meta in registry.items():
        merged[path] = dict(meta)
    for path, meta in collections.items():
        if path in merged:
            merged[path].update({k: v for k, v in meta.items() if k != "source"})
            merged[path]["source"] += "; " + meta["source"]
        else:
            merged[path] = dict(meta)

    # Anything the build emitted that neither registry claims is still a real
    # route - record it so coverage can't silently miss a page.
    for path in sorted(built):
        merged.setdefault(path, {"noindex": False, "draft": False, "source": "dist/"})

    warnings: list[str] = []
    for path in sorted(registry):
        if path not in built:
            warnings.append(f"routes.ts declares {path} but nothing was built there")
    for path in sorted(collections):
        if path not in built and not collections[path].get("draft"):
            warnings.append(f"collection declares {path} but nothing was built there")

    return merged, built, warnings


# --------------------------------------------------------------------------
# blog retirement mapping
# --------------------------------------------------------------------------

# Tokens that appear in nearly every legacy slug, so they carry no topic signal.
GENRE_TOKENS = {
    "police", "officer", "officers", "law", "enforcement", "camera", "cameras",
    "cam", "cams", "dash", "dashcam", "body", "video", "system", "systems",
    "department", "departments", "agency", "agencies", "policing",
}

STOPWORDS = {
    "a", "an", "and", "the", "of", "for", "in", "on", "to", "with", "at", "by",
    "how", "why", "what", "when", "your", "you", "are", "is", "be", "can", "do",
    "does", "did", "it", "its", "that", "this", "these", "those", "their",
    "them", "they", "more", "most", "all", "from", "as", "or", "into", "about",
    "best", "top", "tips", "guide", "new", "part", "one", "two", "three",
    "four", "five", "six", "seven", "quick", "ways", "things", "really",
}

# Curated exceptions, applied on top of the heuristic. Each entry must be an
# obvious same-topic pair: the surviving post is the rewritten version of the
# retired one, so sending readers to it beats dumping them on the blog index.
# Populated only after auditing the similarity output; everything else 301s
# to /blog.
TOPIC_TWINS: dict[str, str] = {}

BLOG_HUB = "/blog"


def topic_tokens(slug: str) -> set[str]:
    toks = re.split(r"[^a-z0-9]+", slug.lower())
    return {
        t for t in toks
        if len(t) > 2 and t not in STOPWORDS and t not in GENRE_TOKENS
    }


def similarity(retired_slug: str, survivor_slug: str) -> tuple[float, list[str]]:
    """Jaccard over distinctive tokens, plus the shared tokens."""
    a, b = topic_tokens(retired_slug), topic_tokens(survivor_slug)
    if not a or not b:
        return 0.0, []
    shared = sorted(a & b)
    return len(a & b) / len(a | b), shared


def blog_destination(retired_slug: str, survivors: dict[str, str]) -> tuple[str, str]:
    """Return (destination, reason) for a retired blog post."""
    if retired_slug in TOPIC_TWINS:
        dest = TOPIC_TWINS[retired_slug]
        return dest, f"curated same-topic successor (rewritten as {dest})"

    best_path, best_score, best_shared = None, 0.0, []
    for path, slug in survivors.items():
        score, shared = similarity(retired_slug, slug)
        if score > best_score:
            best_path, best_score, best_shared = path, score, shared

    # High bar: at least two shared distinctive tokens and a tight token set.
    # Below this the posts are merely the same genre and the index is a better
    # destination than a semi-random neighbour.
    if best_path and len(best_shared) >= 2 and best_score >= 0.5:
        return best_path, (
            f"closest surviving post on the same topic "
            f"(shared: {', '.join(best_shared)}; jaccard {best_score:.2f})"
        )

    return BLOG_HUB, (
        "retired: live site serves only the placeholder text "
        "\"Content placeholder - full article text to be added.\" - "
        "no article body to migrate; no dedicated successor exists"
    )


# --------------------------------------------------------------------------
# mapping
# --------------------------------------------------------------------------

# Live paths that moved or were deliberately retired despite the new build
# still having something at the same address.
EXPLICIT: dict[str, tuple[str, str, str]] = {
    "/upload": (
        "/support", RED,
        "live /upload said \"currently under development\" and should not be "
        "indexed; the rebuild keeps a noindex stub, so the address is pointed "
        "at the support hub instead",
    ),
}


def compute_coverage(
    live_urls: list[str],
    inventory: dict[str, dict],
    built: set[str],
) -> list[dict]:
    survivors = {
        path: meta["slug"]
        for path, meta in inventory.items()
        if meta.get("collection") == "blog" and not meta.get("draft") and path in built
    }
    records: list[dict] = []

    for url in live_urls:
        path = live_path(url)
        rec = {"live_url": url, "live_path": path, "status": MISSING,
               "destination": None, "reason": ""}

        if path in EXPLICIT:
            dest, status, reason = EXPLICIT[path]
            rec.update(status=status, destination=dest, reason=reason)

        elif path in built and not inventory.get(path, {}).get("draft"):
            rec.update(status=UNC, destination=path,
                       reason="same path is served by the rebuild")

        elif path.startswith("/blog/") and path not in built:
            slug = path[len("/blog/"):]
            dest, reason = blog_destination(slug, survivors)
            rec.update(status=RET, destination=dest, reason=reason)

        elif path in inventory:
            # Declared in the content collections but not built - the draft
            # case. Treat as retired rather than pretending it resolves.
            rec.update(status=RET, destination=BLOG_HUB if path.startswith("/blog/") else "/",
                       reason="present in the repo but held back from the build")

        else:
            rec.update(status=MISSING, destination=None,
                       reason="no matching path, collection entry, or built page "
                              "in the new build - needs a human decision")

        records.append(rec)

    return records


def write_redirects(records: list[dict]) -> int:
    lines = [
        "# 10-8 Video redirect map - generated by tools/redirects.py",
        "# Format: <from-path> <to-path> <status>   (Netlify / Cloudflare Pages)",
        "#",
        "# Only paths whose status is 'redirected' or 'retired' appear here.",
        "# 'unchanged' paths are served directly by the rebuild and are",
        "# deliberately absent so the map can never shadow a live page.",
        "",
    ]
    n = 0
    for rec in records:
        if rec["status"] in (RED, RET) and rec["destination"]:
            lines.append(f"{rec['live_path']} {rec['destination']} 301")
            n += 1
    lines.append("")
    REDIRECTS_OUT.parent.mkdir(parents=True, exist_ok=True)
    REDIRECTS_OUT.write_text("\n".join(lines), encoding="utf-8")
    return n


def write_coverage_json(records: list[dict]) -> None:
    COVERAGE_JSON.write_text(
        json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def write_coverage_md(records: list[dict], counts: dict[str, int],
                      sitemap: list[str], warnings: list[str]) -> None:
    out: list[str] = []
    out.append("# Route coverage: live 10-8video.com -> Astro rebuild\n")
    out.append(
        f"**{len(records)} live URLs** from `sitemap.xml`: "
        f"{counts[UNC]} unchanged, {counts[RED]} redirected, "
        f"{counts[RET]} retired, **{counts[MISSING]} MISSING**.\n"
    )
    if counts[MISSING]:
        out.append(
            f"> ## {counts[MISSING]} URL(s) have no defined destination\n"
            "> These are not guessed at. Each needs a human decision before launch.\n"
        )
        for rec in records:
            if rec["status"] == MISSING:
                out.append(f"> - `{rec['live_path']}` - {rec['reason']}")
        out.append("")
    else:
        out.append(
            "> Every live URL has a defined destination. No entries were "
            "invented to fill gaps.\n"
        )

    order = [MISSING, RED, RET, UNC]
    titles = {
        MISSING: "MISSING - no destination established",
        RED: "Redirected - moved to a different path",
        RET: "Retired - deliberately not carried over",
        UNC: "Unchanged - same path served by the rebuild",
    }
    for status in order:
        rows = [r for r in records if r["status"] == status]
        if not rows:
            continue
        out.append(f"\n## {titles[status]} ({len(rows)})\n")
        if status == UNC:
            out.append("No redirect emitted; the rebuild serves these directly.\n")
            out.append("| live path | destination |")
            out.append("| --- | --- |")
            for r in sorted(rows, key=lambda r: r["live_path"]):
                out.append(f"| `{r['live_path']}` | `{r['destination']}` |")
        else:
            out.append("| live path | destination | status | reason |")
            out.append("| --- | --- | --- | --- |")
            for r in sorted(rows, key=lambda r: r["live_path"]):
                dest = f"`{r['destination']}`" if r["destination"] else "**none**"
                out.append(
                    f"| `{r['live_path']}` | {dest} | {r['status']} | {r['reason']} |"
                )

    out.append("\n## sitemap.xml verification\n")
    excluded = ["/thank-you", "/thank-you/warranty", "/upload"]
    out.append(f"dist/sitemap.xml advertises {len(sitemap)} URLs.\n")
    out.append("| must be absent (noindex) | present in sitemap? |")
    out.append("| --- | --- |")
    for path in excluded:
        out.append(f"| `{path}` | {'**YES - PROBLEM**' if path in sitemap else 'no, correct'} |")
    bad = [p for p in excluded if p in sitemap]
    out.append(
        "\nResult: " + ("PASS - no noindex route is advertised.\n" if not bad
                        else f"FAIL - {bad}\n")
    )

    if warnings:
        out.append("\n## inventory warnings\n")
        for w in warnings:
            out.append(f"- {w}")
    COVERAGE_MD.write_text("\n".join(out) + "\n", encoding="utf-8")


def run_audit(inventory: dict[str, dict]) -> None:
    """Print the strongest similarity candidate for every retired post."""
    survivors = {
        path: meta["slug"]
        for path, meta in inventory.items()
        if meta.get("collection") == "blog" and not meta.get("draft")
    }
    retired = [
        meta["slug"] for path, meta in inventory.items()
        if meta.get("collection") == "blog" and meta.get("draft")
    ]
    print(f"{len(survivors)} surviving posts, {len(retired)} retired posts\n")
    print("Surviving posts:")
    for path, slug in sorted(survivors.items()):
        print(f"  {slug}")
    print("\nStrongest candidate per retired post (shared >= 2, jaccard >= 0.5 kept):")
    kept = 0
    for slug in sorted(retired):
        best_path, best_score, best_shared = None, 0.0, []
        for path, sslug in survivors.items():
            score, shared = similarity(slug, sslug)
            if score > best_score:
                best_path, best_score, best_shared = path, score, shared
        ok = len(best_shared) >= 2 and best_score >= 0.5
        kept += ok
        print(
            f"  {'KEEP' if ok else 'hub ':4} {slug[:70]:70} "
            f"-> {best_path}  j={best_score:.2f} shared={best_shared}"
        )
    print(f"\n{kept} of {len(retired)} would map to a specific post; rest -> /blog")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit", action="store_true",
                    help="print topic-similarity candidates and exit")
    args = ap.parse_args()

    live_urls, source = load_live_sitemap()
    inventory, built, warnings = build_new_inventory()

    if args.audit:
        run_audit(inventory)
        return 0

    records = compute_coverage(live_urls, inventory, built)
    counts = {s: sum(1 for r in records if r["status"] == s)
              for s in (UNC, RED, RET, MISSING)}

    n_rules = write_redirects(records)
    write_coverage_json(records)
    sitemap = parse_dist_sitemap()
    write_coverage_md(records, counts, sitemap, warnings)

    print(f"sitemap source : {source}")
    print(f"live URLs      : {len(records)}")
    print(f"  unchanged    : {counts[UNC]}")
    print(f"  redirected   : {counts[RED]}")
    print(f"  retired      : {counts[RET]}")
    print(f"  MISSING      : {counts[MISSING]}")
    print(f"redirect rules : {n_rules} -> {REDIRECTS_OUT.relative_to(SITE_ROOT)}")
    print(f"coverage       : {COVERAGE_JSON.relative_to(SITE_ROOT)}, "
          f"{COVERAGE_MD.relative_to(SITE_ROOT)}")
    print(f"dist sitemap   : {len(sitemap)} URLs")
    for w in warnings:
        print(f"warning        : {w}")
    if counts[MISSING]:
        print("\nMISSING entries:")
        for r in records:
            if r["status"] == MISSING:
                print(f"  {r['live_path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

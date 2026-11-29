#!/usr/bin/env python3
"""
Post-extraction cleanup + triage.

Two things surfaced that change the plan:

1. 82 of the 93 live blog posts have NO article body. The live site serves a
   title, an auto-truncated meta description, a date, and the literal string
   "Content placeholder - full article text to be added." Restyling an empty
   page is pointless, and shipping 82 empty pages would repeat exactly the
   defect the audit flagged on /upload. They are marked draft + noindex so they
   do not build until someone writes them or decides to drop them.

2. The React chrome above the fold leaks into the extracted bodies as nav lists.
   Stripped here so page templates start from content, not from a menu.
"""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTENT = ROOT / "src" / "content"

CHROME_LINES = re.compile(
    r"^(- \[[^\]]+\]\(/(products|about|support|why-no-contracts|contact|order|downloads|samples|testimonials)[^)]*\)"
    r"|U\.S\. Based Technical Support|Products|Company|Support|Compare Costs"
    r"|10-8 Video Systems, LLC|Monday - Friday, 8 AM - 5 PM CST|Back to top.*)$"
)
PLACEHOLDER = re.compile(r"Content placeholder|full article text to be added", re.I)


def split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Minimal frontmatter reader: flat key: value pairs only."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    head = text[3:end].strip("\n")
    body = text[end + 4 :]
    data = {}
    for line in head.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            data[key.strip()] = value.strip()
    return data, body


def write(fm: dict[str, str], body: str, path: pathlib.Path, order: list[str]) -> None:
    lines = ["---"]
    for key in order:
        if key in fm:
            lines.append(f"{key}: {fm[key]}")
    for key, value in fm.items():
        if key not in order:
            lines.append(f"{key}: {value}")
    lines += ["---", "", body.strip(), ""]
    path.write_text("\n".join(lines))


def clean_body(body: str) -> str:
    kept = [line for line in body.splitlines() if not CHROME_LINES.match(line.strip())]
    out = "\n".join(kept)
    out = re.sub(r"\n{3,}", "\n\n", out)
    # Drop the duplicated H1 that the extractor already promoted to frontmatter.
    out = re.sub(r"^#\s+.*\n+", "", out.strip())
    return out.strip()


def main() -> int:
    triage = {"placeholders": [], "real_posts": [], "pages_cleaned": 0}

    # ---- blog ------------------------------------------------------------
    for path in sorted((CONTENT / "blog").glob("*.md")):
        fm, body = split_frontmatter(path.read_text())
        body = clean_body(body)
        is_placeholder = bool(PLACEHOLDER.search(body)) or len(body) < 200

        if is_placeholder:
            fm["draft"] = "true"
            fm["noindex"] = "true"
            fm["tags"] = '["legacy", "needs-copy"]'
            body = (
                "> **This post has no article body on the live site.**\n"
                "> The current 10-8video.com serves a title, a date, and the text\n"
                '> "Content placeholder - full article text to be added." It is held\n'
                "> back from the build until the copy is written or the route is retired.\n"
            )
            triage["placeholders"].append(fm.get("slug", path.stem).strip('"'))
        else:
            fm["noindex"] = "false"
            fm["tags"] = '["legacy"]'
            triage["real_posts"].append(
                {"slug": fm.get("slug", path.stem).strip('"'), "words": len(body.split())}
            )

        write(fm, body, path, ["title", "description", "slug", "date", "author", "tags", "noindex", "draft"])

    # ---- pages -----------------------------------------------------------
    for path in sorted((CONTENT / "pages").glob("*.md")):
        fm, body = split_frontmatter(path.read_text())
        cleaned = clean_body(body)
        if cleaned != body.strip():
            triage["pages_cleaned"] += 1
        write(fm, cleaned, path, ["route", "kind", "title", "description", "ogImage", "words"])

    # ---- deployments -----------------------------------------------------
    for path in sorted((CONTENT / "deployments").glob("*.md")):
        fm, body = split_frontmatter(path.read_text())
        write(fm, clean_body(body), path, ["title", "agency", "state", "description", "slug", "date"])

    (ROOT / "tools" / "triage.json").write_text(json.dumps(triage, indent=2) + "\n")

    print(f"blog: {len(triage['real_posts'])} with real copy, {len(triage['placeholders'])} placeholders held back")
    print(f"pages cleaned of nav chrome: {triage['pages_cleaned']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

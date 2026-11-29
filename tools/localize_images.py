#!/usr/bin/env python3
"""Rewrites remote live-site image URLs in the extracted content to local paths."""
from __future__ import annotations

import json
import urllib.parse
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTENT = ROOT / "src" / "content"
MAPPING = json.loads((ROOT / "tools" / "image-map.json").read_text())

# The masthead already renders the company mark; a logo badge in the body is noise.
DROP = {"/logo.png"}


def main() -> int:
    total = 0
    for folder in ("blog", "deployments", "pages"):
        for path in (CONTENT / folder).glob("*.md"):
            text = path.read_text()
            original = text

            # Drop whole image blocks for assets we intentionally do not carry.
            for src in DROP:
                encoded = re.escape(src)
                text = re.sub(
                    r"\n*!\[[^\]]*\]\(/_next/image\?url=" + encoded + r"[^)]*\)\n*",
                    "\n",
                    text,
                )

            # Point everything else at the downloaded local copy.
            def replace(match: re.Match[str]) -> str:
                raw = urllib.parse.unquote(match.group(1))
                src = "/" + raw.split("&")[0].lstrip("/")
                local = MAPPING.get(src)
                return f"]({local})" if local else match.group(0)

            text = re.sub(r"\]\(/_next/image\?url=([^)\s]+)\)", replace, text)
            text = re.sub(r"\n{3,}", "\n\n", text)

            if text != original:
                path.write_text(text)
                total += 1

    print(f"rewrote images in {total} content files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

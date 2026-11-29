#!/usr/bin/env python3
"""
Final content repairs found by the audit harness.

1. Cloudflare email obfuscation. The live site is behind Cloudflare, which
   rewrites mailto links into /cdn-cgi/l/email-protection#<hex>. The extractor
   carried those through, so the built site shipped links whose visible text is
   the literal string "[email protected]". Decoded back into real mailto links.
     Encoding: byte 0 is the XOR key, each following byte is XORed with it.

2. The company badge. /uploads/logo.png is a white-on-transparent mark built for
   a dark background. It was being rendered as an inline content image on the
   light theme, where it is essentially invisible on 11 pages. The masthead
   already renders the mark, so the inline copy is redundant and removed.

3. The procurement PDF. /support links to a PDF that exists on the live site but
   was never carried over, leaving a dangling internal link. Now downloaded and
   linked by a local path.
"""
from __future__ import annotations

import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTENT = ROOT / "src" / "content"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126 Safari/537.36"}

CF_LINK = re.compile(r"\[([^\]]*)\]\(/cdn-cgi/l/email-protection#([0-9a-fA-F]+)\)")
BADGE = re.compile(r"!\[[^\]]*\]\(/uploads/logo\.png\)")
PDF_LINK = re.compile(
    r"\[([^\]]*)\]\(/Procurement-&(?:amp;)?-Risk-Mitigation-Summary\.pdf\)"
)


def decode_cf(hexpayload: str) -> str:
    raw = bytes.fromhex(hexpayload)
    key = raw[0]
    return "".join(chr(byte ^ key) for byte in raw[1:])


def main() -> int:
    stats = {"emails": 0, "badges": 0, "pdf": 0}

    # ---- PDF: fetch it once so the link has a real target ------------------
    pdf = ROOT / "public" / "downloads" / "10-8-procurement-and-risk-mitigation-summary.pdf"
    if not pdf.exists():
        pdf.parent.mkdir(parents=True, exist_ok=True)
        url = "https://www.10-8video.com/Procurement-%26-Risk-Mitigation-Summary.pdf"
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
            pdf.write_bytes(r.read())
        print(f"downloaded procurement PDF: {pdf.stat().st_size} bytes")

    for path in sorted(CONTENT.rglob("*.md")):
        text = original = path.read_text()

        def mailto(match: re.Match[str]) -> str:
            nonlocal stats
            try:
                address = decode_cf(match.group(2))
            except Exception:
                return match.group(0)
            if "@" not in address:
                return match.group(0)
            stats["emails"] += 1
            return f"[{address}](mailto:{address})"

        text = CF_LINK.sub(mailto, text)
        text = re.sub(r"\[email\s*\xa0?protected\]", "our support team", text)

        text, removed = BADGE.subn("", text)
        stats["badges"] += removed

        text, replaced = PDF_LINK.subn(
            r"[\1](/downloads/10-8-procurement-and-risk-mitigation-summary.pdf)", text
        )
        stats["pdf"] += replaced

        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"^\s*\n", "", text)
        if text != original:
            path.write_text(text)

    print(f"cloudflare emails decoded: {stats['emails']}")
    print(f"invisible badge images removed: {stats['badges']}")
    print(f"procurement PDF links repaired: {stats['pdf']}")

    # Verify nothing was missed.
    leftover = []
    for path in sorted(CONTENT.rglob("*.md")):
        body = path.read_text()
        if "cdn-cgi" in body or "/uploads/logo.png" in body:
            leftover.append(path.name)
    print(f"leftover offenders: {leftover if leftover else 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

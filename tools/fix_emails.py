#!/usr/bin/env python3
"""
Repairs Cloudflare email obfuscation in the extracted content.

The live site sits behind Cloudflare, which rewrites every mailto link and bare
email address into /cdn-cgi/l/email-protection#<hex>. The extractor carried that
through, so four pages shipped anchors whose visible text was the literal string
"[email protected]". All of them broken, none of them intentional.

Encoding: byte 0 of the hex payload is the XOR key; each following byte is the
address byte XORed with it.

Handles all three shapes the crawler produced:
  [[email protected]](/cdn-cgi/l/email-protection#HEX)   double-bracket (title + path)
  [email](/cdn-cgi/l/email-protection#HEX)               normal markdown link
  /cdn-cgi/l/email-protection#HEX                        bare path
"""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTENT = ROOT / "src" / "content"

# Loose on the label so it catches [[...]], [...], and anything already mangled.
LINK = re.compile(r"\[{1,2}[^\]]*\]{1,2}\(/cdn-cgi/l/email-protection#([0-9a-fA-F]+)\)")
BARE = re.compile(r"(?<![(\[=\"])(/cdn-cgi/l/email-protection#([0-9a-fA-F]+))")


def decode(hexpayload: str) -> str | None:
    try:
        raw = bytes.fromhex(hexpayload)
    except ValueError:
        return None
    if len(raw) < 2:
        return None
    key = raw[0]
    address = "".join(chr(byte ^ key) for byte in raw[1:])
    return address if "@" in address and " " not in address else None


def main() -> int:
    fixed = 0
    unresolved: list[str] = []

    for path in sorted(CONTENT.rglob("*.md")):
        text = original = path.read_text()
        cache: dict[str, str] = {}

        def resolve(hexpayload: str) -> str | None:
            if hexpayload not in cache:
                address = decode(hexpayload)
                if address:
                    cache[hexpayload] = f"[{address}](mailto:{address})"
            return cache.get(hexpayload)

        def on_link(match: re.Match[str]) -> str:
            nonlocal fixed
            replacement = resolve(match.group(1))
            if not replacement:
                return match.group(0)
            fixed += 1
            return replacement

        text = LINK.sub(on_link, text)

        def on_bare(match: re.Match[str]) -> str:
            nonlocal fixed
            replacement = resolve(match.group(2))
            if not replacement:
                return match.group(0)
            fixed += 1
            return replacement

        text = BARE.sub(on_bare, text)

        # Any surviving artifact means the address could not be recovered.
        if "cdn-cgi" in text:
            unresolved.append(path.name)

        if text != original:
            path.write_text(text)

    print(f"cloudflare obfuscated emails repaired: {fixed}")
    print(f"files still containing cdn-cgi: {unresolved if unresolved else 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

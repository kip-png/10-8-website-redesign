#!/usr/bin/env python3
"""
Generates the brand asset set the audit said was missing or wrong.

  public/favicon.ico            16/32/48 multi-size            (audit item 5)
  public/icon.svg               square mark, SVG
  public/apple-touch-icon.png   180x180
  public/icon-192.png / 512     PWA icons
  public/site.webmanifest       name, theme_color, icon set
  public/og/*.png               1200x630 social cards         (audit item 8)
  src/lib/og-manifest.json      REAL dimensions, so SEO.astro never lies

Renders with headless Chrome so the approved Barlow webfont is used exactly as
shipped. Dimensions in the manifest are read back off the written files, never
assumed.
"""
import json
import pathlib
import subprocess
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
TOOLS = ROOT / "tools"
TMP = ROOT / ".asset-build"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FONTDIR = PUBLIC / "fonts"
BRANDDIR = PUBLIC / "brand"

OG_W, OG_H = 1200, 630

# ---------------------------------------------------------------- card set
# One card per page family plus one per product, so a share of any key page
# renders as that page rather than as the master logo (what the live site does).
CARDS = [
    dict(file="default.png", kind="Law Enforcement Video Systems",
         title="The witness that never blinks.",
         sub="In-car video, body cameras, and agency-controlled evidence.",
         art="products/all-products.webp"),
    dict(file="arsenal-in-car.png", kind="Arsenal Hardware",
         title="In-car video system",
         sub="Multi-channel HD recording in the patrol vehicle.",
         art="products/in-car-dvr-hero.webp"),
    dict(file="arsenal-mk2-body-camera.png", kind="Arsenal Hardware",
         title="MK2 body camera",
         sub="The record goes with the officer.",
         art="products/body-camera-hero.webp"),
    dict(file="multi-camera-coverage.png", kind="Arsenal Hardware",
         title="Multi-camera coverage",
         sub="Configure the angles your agency actually needs.",
         art="products/front-camera-hero.webp"),
    dict(file="arsenal-storage-server.png", kind="Agency-Controlled Storage",
         title="Your evidence. At your agency.",
         sub="On-premise evidence storage, configured per department.",
         art="products/arsenal-storage-server-photo.png"),
    dict(file="software.png", kind="Arsenal Software",
         title="Arsenal Command",
         sub="The work after the recording. Included with supported hardware.",
         art=None),
    dict(file="no-monthly-fees.png", kind="Ownership",
         title="Buy the system. Own the software.",
         sub="No mandatory monthly fees on the platform that runs your hardware.",
         art=None),
    dict(file="compare.png", kind="Comparison",
         title="10-8 Video vs. Axon",
         sub="A side-by-side for smaller agencies.",
         art=None),
    dict(file="support.png", kind="Support",
         title="US-based technical support",
         sub="Talk to technicians who understand US law enforcement.",
         art=None),
    dict(file="about.png", kind="Company",
         title="Born in the front seat of a patrol car.",
         sub="Law enforcement owned and operated since 2008.",
         art="products/all-products.webp"),
    dict(file="agency-deployments.png", kind="Agency Deployments",
         title="Departments in the field",
         sub="Reported configurations and operational takeaways.",
         art=None),
    dict(file="products.png", kind="Arsenal Hardware",
         title="One system. Every angle.",
         sub="DVR, body camera, cameras, monitor, charger.",
         art="products/all-products.webp"),
]


def render(template: str, out: str, width: int, height: int, subs: dict) -> None:
    html = (TOOLS / "templates" / template).read_text()
    for key, value in subs.items():
        html = html.replace(f"__{key}__", value)
    TMP.mkdir(exist_ok=True)
    page = TMP / (pathlib.Path(out).stem + ".html")
    page.write_text(html)

    subprocess.run(
        [
            CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--force-device-scale-factor=1", "--allow-file-access-from-files",
            f"--window-size={width},{height}", f"--screenshot={out}",
            f"file://{page}",
        ],
        check=True,
        capture_output=True,
    )


def main() -> int:
    if not pathlib.Path(CHROME).exists():
        print("Chrome not found", file=sys.stderr)
        return 1

    manifest: dict[str, dict[str, int]] = {}

    # ---- icon + favicon set ------------------------------------------------
    icon_master = TMP / "icon-512.png"
    TMP.mkdir(exist_ok=True)
    render("icon.html", str(icon_master), 512, 512, {"FONTDIR": str(FONTDIR)})

    with Image.open(icon_master) as master:
        master = master.convert("RGBA")
        for size in (512, 192, 180):
            name = {512: "icon-512.png", 192: "icon-192.png", 180: "apple-touch-icon.png"}[size]
            master.resize((size, size), Image.LANCZOS).save(PUBLIC / name)
        master.resize((48, 48), Image.LANCZOS).save(
            PUBLIC / "favicon.ico",
            sizes=[(16, 16), (32, 32), (48, 48)],
        )

    # Crisp vector mark for modern browsers.
    (PUBLIC / "icon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="10-8 Video">'
        '<rect width="512" height="512" fill="#18202a"/>'
        '<text x="256" y="268" text-anchor="middle" font-family="Barlow,Helvetica,Arial,sans-serif" '
        'font-size="176" font-weight="600" letter-spacing="-9" fill="#ffffff">10-8</text>'
        '<rect x="152" y="330" width="208" height="18" rx="2" fill="#1133da"/>'
        "</svg>\n"
    )

    (PUBLIC / "site.webmanifest").write_text(json.dumps({
        "name": "10-8 Video Systems",
        "short_name": "10-8 Video",
        "description": "In-car video, body cameras, and agency-controlled evidence storage for U.S. law enforcement.",
        "start_url": "/",
        "display": "browser",
        "background_color": "#f5f6f8",
        "theme_color": "#f5f6f8",
        "icons": [
            {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml"},
        ],
    }, indent=2) + "\n")

    # ---- social cards ------------------------------------------------------
    og_dir = PUBLIC / "og"
    og_dir.mkdir(exist_ok=True)
    for card in CARDS:
        out = og_dir / card["file"]
        if card["art"]:
            art = f'<img src="file://{PUBLIC / card["art"]}" alt="">'
            art_class = ""
        else:
            art = ""
            art_class = "plain"
        render(
            "og-card.html",
            str(out),
            OG_W,
            OG_H,
            {
                "FONTDIR": str(FONTDIR),
                "BRANDDIR": str(BRANDDIR),
                "KIND": card["kind"],
                "TITLE": card["title"],
                "TITLECLASS": "long" if len(card["title"]) > 26 else "",
                "SUB": card["sub"],
                "ART": art,
                "ARTCLASS": art_class,
            },
        )
        with Image.open(out) as img:
            manifest[f"/og/{card['file']}"] = {"width": img.width, "height": img.height}

    (ROOT / "src" / "lib" / "og-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )

    print(f"icons + favicon.ico written to {PUBLIC}")
    print(f"{len(CARDS)} social cards written to {og_dir}")
    print(f"manifest: {ROOT / 'src/lib/og-manifest.json'}")
    for key, dims in sorted(manifest.items()):
        print(f"  {key}  {dims['width']}x{dims['height']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

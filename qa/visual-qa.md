# Visual QA — 10-8 Video site (Astro 5 static build)

**Site:** `/Users/johnny5/Projects/10-8-video-redesign/site`
**Build:** `npx astro build` → 52 pages, `dist/` (exit 0)
**Served with:** `npx astro preview` (see "Serving" note below — this matters)
**Date of run:** 2026-09-22
**Viewports:** 1440x900 (desktop), 390x844 (mobile)
**Routes covered:** 18 · **Screenshots:** 36 (`qa/screens/`)

---

## 0. Read this first — the obvious mobile failure is a measurement artifact

The first pass used the literal command from the brief:

```
--headless=new --screenshot=OUT.png --window-size=390,844 http://localhost:8787/PATH
```

Every one of the 18 mobile PNGs came out looking catastrophically broken: headings, paragraphs,
the phone number and even the sticky CTA button sliced mid-glyph at the right edge, and no
hamburger in the header. **That reading is wrong, and it is wrong because of the capture method,
not the site.** On macOS, Chrome will not make a window narrower than ~500px; `--window-size=390,844`
still writes a 390px-wide PNG, but that PNG is the *left slice* of a ~500px-wide layout. So it
looks like ~110px of content is missing off the right edge, because it is — from the image, not from the page.

Re-captured with Playwright + CDP device-metrics emulation (a true layout viewport, not a window size).
Hard numbers, all 18 routes, both viewports:

```
innerWidth = 390   documentElement.scrollWidth = 390   overflow = 0   offenders = 0
```

**Zero horizontal overflow on every route at a real 390px.** And the mobile header is fine:

```
<button class="menu-toggle">Menu +</button>   visible, right edge = 372px   (inside 390)
```

So the mobile hamburger exists and no text is clipped. The raw artifact captures are preserved in
`qa/screens-chrome/` for reference; `qa/screens/` holds the corrected set that this report is based on.
Anyone re-checking mobile with `--window-size` alone will reproduce the false alarm.

**Second serving correction.** The brief's `python3 -m http.server --directory dist` cannot serve the
site's 404 page: it returns Python's own 469-byte `Error response` page instead of `dist/404.html`.
The 404 route was therefore re-tested against `astro preview`, which serves the real `404.html`
(`Page not found | 10-8 Video`, 14.5KB) with a 404 status.

---

## 1. Per-route verdict

Verdict legend: **PASS** = styled, correct layout, no overflow, no broken images.
**PASS (defect)** = structurally sound but carries a listed visual defect. **WEAK** = renders
correctly but the above-the-fold content is effectively empty/unusable.

Consistent across **all 36** shots unless noted: real CSS applied (custom sans-serif, brand blue,
no serif/blue-underline fallback anywhere); header present; no horizontal overflow; no broken images.

| Route | Viewport | Verdict | Notes |
|---|---|---|---|
| `/` | desktop | PASS | Hero, nav, product photo all correct. Consent card overlays hero image lower-left. |
| `/` | mobile | PASS | Full-width layout, `Menu +` present, sticky CTA bar present. |
| `/products` | desktop | PASS (defect) | **`logo.png` renders nearly invisible** below the divider (see D1). |
| `/products` | mobile | PASS (defect) | Same invisible logo; consent card covers the following section. |
| `/products/arsenal-mk2-body-camera` | desktop | PASS | Product photo loads; consent card overlaps its lower-left. |
| `/products/arsenal-mk2-body-camera` | mobile | PASS | H1 wraps to two lines cleanly. |
| `/products/arsenal-in-car` | desktop | PASS | Hero photo loads. |
| `/products/arsenal-in-car` | mobile | PASS | Consent card hides the section below the CTA. |
| `/compare/axon-alternative-for-small-agencies` | desktop | PASS | Table 3col x 9row fits (692px wide, right edge 771). |
| `/compare/axon-alternative-for-small-agencies` | mobile | PASS | Table fits (354px, right 372) but stretches to **2738px tall** — 2.5x desktop height. Readability concern, not overflow. |
| `/why-no-contracts` | desktop | PASS (defect) | Same invisible `logo.png`. |
| `/why-no-contracts` | mobile | PASS (defect) | Same. |
| `/support` | desktop | PASS | No images on page. Consent card covers the paragraph under the divider. |
| `/support` | mobile | PASS | Sticky CTA + consent card cover lower ~37% of screen. |
| `/support/faqs` | desktop | **WEAK** | **No FAQ question or answer visible above the fold** (see D3). Section is 1632px tall, starts y=590. |
| `/support/faqs` | mobile | **WEAK** | Same — frame is hero only; Q&A begins below fold. |
| `/contact` | desktop | PASS | Form + "Talk to a human" card render correctly. Consent card hides left form column labels — only `...r about us?`, `...to say`, `...rtment` legible. |
| `/contact` | mobile | PASS | Layout correct; form is below the fold. |
| `/order` | desktop | PASS (defect) | Same invisible `logo.png`; consent card hides left form labels. |
| `/order` | mobile | PASS (defect) | Same. |
| `/about` | desktop | PASS (defect) | Same invisible `logo.png`; `founder.jpg` (685x845) loads fine. |
| `/about` | mobile | PASS (defect) | Same. |
| `/agency-deployments` | desktop | PASS | Deployment cards render, no broken imagery. |
| `/agency-deployments` | mobile | PASS | Correct. |
| `/agency-deployments/scottsboro-police-department-body-camera-deployment` | desktop | PASS | Consent card covers part of the "Reported configuration" bullet list. |
| `/agency-deployments/scottsboro-police-department-body-camera-deployment` | mobile | PASS | Correct. |
| `/blog` | desktop | PASS | Post card grid starts; consent card covers the first card's title. |
| `/blog` | mobile | PASS | Correct. |
| `/blog/the-power-of-body-cameras-in-de-escalation` | desktop | PASS | Long-form body legible, dark-on-light. Consent card blankets mid-article. |
| `/blog/the-power-of-body-cameras-in-de-escalation` | mobile | PASS | Correct. |
| `/testimonials` | desktop | PASS (defect) | Same invisible `logo.png`. All 11 department logos load (`lincoln-co-ok`, `oshkoshpd`, `mountainview`, `grantcounty`, `FairviewTX`, `oglalaDPS`, `russellville`, `PrimeraPD`, `humbolt`, `Franklintwnshp`, `swansboro-pd-nc`). |
| `/testimonials` | mobile | PASS (defect) | Same. |
| `/privacy` | desktop | PASS | Legal body legible. |
| `/privacy` | mobile | PASS | Correct. |
| `/does-not-exist` | desktop | **PASS** | Properly branded 404: nav, "404" eyebrow, "That page is not here.", "Back to the homepage" button, full 5-column footer in frame. |
| `/does-not-exist` | mobile | **PASS** | Same, correctly branded and styled. |

**Footer:** present in the DOM on all 18 routes (24 links each). Visible in frame only on the two 404
shots, because those pages are short enough; on every other route it sits below the 900px/844px fold.
Not a defect — a property of above-the-fold captures. First-load viewport coverage is confirmed on all 18 routes
(`documentElement.scrollWidth == innerWidth`).

---

## 2. Prioritised defects

### D1 — `logo.png` is a white-on-transparent logo rendered on a light page background → effectively invisible
**Severity: HIGH** · Affects **11 content pages** · Evidence: `qa/screens/products-desktop.png`,
`qa/screens/about-desktop.png`, `qa/screens/why-no-contracts-desktop.png`,
`qa/screens/testimonials-desktop.png`, `qa/screens/order-desktop.png`

This is the only defect that makes a page actively look broken. Every content page includes the same
inline hero-adjacent image:

```
![10-8 Video Systems - Law Enforcement Owned and Operated company badge ...](/uploads/logo.png)
```

Referenced from: `products.md`, `about.md`, `order.md`, `why-no-contracts.md`, `testimonials.md`,
`products-arsenal-in-car.md`, `products-arsenal-mk2-body-camera.md`,
`products-multi-camera-coverage.md`, `products-arsenal-storage-server.md`,
`about-why-10-8.md`, `samples.md`.

The asset `/uploads/logo.png` (1200x281) is built for a **dark** background. Pixel analysis of the
source file: corners fully transparent (alpha 0); of the opaque pixels, 1351 are light, 235 mid,
366 dark. The wordmark "VIDEO" and the "DIGITAL EVIDENCE SOLUTIONS" tagline are **white**, and only
the "10-8" numeral is blue. Rendered at 692x163 on the light page background
(`#f5f6f8`), the white lettering disappears and only antialiased grey outlines remain.

My own eyes on a crop of `products-desktop.png` (region 490,660 → 820,900): the graphic reads as a
faint ghost of "DEO" over "OLUTIONS™" — thin pale outlines on near-white, unmistakably a wrong-asset
placement rather than a design choice. A reader scrolling `/products`, `/about`, `/order`,
`/testimonials` or `/why-no-contracts` sees an empty box where a company badge should be.

**Likely fix:** supply a dark-ink variant of the logo for light backgrounds, or place this asset on a
dark section. One asset swap fixes all 11 pages.

### D2 — Cookie consent card is `position:fixed`, z-index 80, and covers content on every page
**Severity: MEDIUM** · All 18 routes, both viewports

Measured, not estimated:

| Viewport | Size | Coverage of viewport height |
|---|---|---|
| desktop 1440x900 | 520x217, at y 669–886 | **24.1%** |
| mobile 390x844 | 370x229, at y 537–766 | **27.2%** |

On mobile the consent card (229px) stacks with the sticky CTA bar (390x71 at y 773–844, 8.4%) so
roughly **300px of an 844px screen — ~35% — is covered by overlays on first load.**

Because it is `z-index: 80` and never dismissed by a screenshot pass, it occludes real content in
every capture. Worst instances, with the exact fragments left legible:

- `/contact` desktop — hides the left form column: only `...r about us?`, `...to say`, `...rtment` show.
- `/order` desktop — hides the left form column the same way.
- `/blog` desktop — hides the first post card title (reads only `...g Truths in Law Enforcement`).
- `/testimonials` desktop — hides the left third of the logo graphic and the copy line above it.
- `/support/faqs` desktop — hides the left half of the section heading.

This is standard consent-banner behaviour and a real user can dismiss it, so it is not a layout bug.
It is flagged because of its size and because it is the single most common reason a page in this set
*looks* empty. If the goal is honest first-impression review, dismiss the banner before capturing.

### D3 — `/support/faqs` has no FAQ content above the fold, at either width
**Severity: MEDIUM** · Evidence: `qa/screens/support-faqs-desktop.png`, `qa/screens/support-faqs-mobile.png`

The FAQ page renders correctly and is *not* collapsed — the Q&A section is 1632px tall (desktop) and
the intro heading "Common questions and answers about the Arsenal ecosystem. Find solutions to
your…" is present. But nothing is visible in the first viewport:

- The `div.page-head` hero alone is **502px tall** (desktop) / 543px (mobile).
- The Q&A section starts at y=590, so only ~310px of it is in a 900px viewport, and its heading line
  sits at ~y=700 — behind the consent card on desktop, and below the fold on mobile.
- Net result: the desktop frame is hero + a fragment `...em. Find solutions to your` at x≈533 + a
  clipped line at the viewport bottom; the mobile frame is hero only (y 0–500), with a blank gap
  y 740–785 before the sticky bar.

Visitors landing on `/support/faqs` see a title and a big empty area. The page needs either a shorter
hero or the first question surfaced higher.

### D4 — `/compare` mobile table is extremely tall
**Severity: LOW** · Evidence: `qa/screens/compare-axon-alternative-for-small-agencies-mobile.png`

No overflow (354px wide inside 390px, right edge 372, `overflow-x: visible` on the parent). But the
3-column x 9-row table is **2738px tall on mobile versus 1091px on desktop** — the columns compress
to ~118px each and text wraps heavily. Legible, just laborious to read. Worth a stacked/card layout
on small screens.

### D5 — Sections below the fold were not visually verified in this pass
**Severity: INFORMATIONAL**

These are viewport captures (not full-page), so the following were checked structurally but not
eyeballed: footer appearance on the 16 non-404 routes (DOM-verified: present, 24 links); mid-page
and lower sections of the long pages (`/about` 4265px, `/testimonials` 8168px, `/` 6132px tall
mobile); the `/contact` and `/order` form controls beneath the consent card; whether the `/compare`
table is visually acceptable as well as non-overflowing. No image anywhere failed to load — all 36
route/viewport combinations were scrolled end-to-end with lazy-loading forced: **0 broken, 0 unloaded,
0 zero-sized images, out of 132 image instances.**

---

## 3. What is definitively NOT broken

Checked and cleared, so nobody re-investigates:

- **No raw/unstyled HTML anywhere.** All 36 shots show real CSS (custom sans-serif, brand blue CTAs, cards, breadcrumbs). No serif fallback, no default blue underlined link lists.
- **No horizontal overflow at any route or viewport.** `scrollWidth == innerWidth` on all 36; zero offending elements.
- **No broken images.** 132 image instances across 36 route/viewport runs: 0 broken, 0 unloaded, 0 zero-sized. All 11 `/testimonials` department logos load.
- **Mobile navigation exists.** `button.menu-toggle` ("Menu +"), visible at right=372px on all 18 mobile routes.
- **Sticky mobile CTA bar exists and renders correctly.** `div.sticky-cta`, 390x71 at y 773–844, text "Call 1-931-297-2292 · Get a custom quote", on all 18 mobile routes.
- **The 404 page is properly designed and branded** — nav, "404" eyebrow, "That page is not here.", a "Back to the homepage" button and the full footer.
- **Body text contrast is fine everywhere.** Body `rgb(24,32,42)` on `rgb(245,246,248)`. No white-on-white or dark-on-dark found.
- **Titles are all correct and unique**, e.g. `Police In-Car Video & Body Camera Systems | 10-8 Video`, `Page not found | 10-8 Video`.

---

## 4. Artifacts produced

| Path | Contents |
|---|---|
| `qa/screens/` | **36 corrected screenshots** (Playwright/CDP), 1440x900 + 390x844, the basis of this report |
| `qa/screens-chrome/` | 36 original `--window-size` captures, kept as evidence of the mobile artifact |
| `qa/measurements.json` | Per route+viewport: innerWidth, scrollWidth, overflow, offenders, header/footer, menu toggle, sticky CTA, image health, colors |
| `qa/imagecheck.json` | Lazy-load-forced image audit across all 36 route/viewport runs |
| `qa/measure.py`, `qa/probe.py`, `qa/imagecheck.py` | Reproducible harnesses |
| `qa/shots.sh` | The original brief-specified capture script (produces the artifact — see §0) |

**Reproduce:**
```bash
cd /Users/johnny5/Projects/10-8-video-redesign/site
npx astro build
npx astro preview --port 8788 &        # NOT python -m http.server; it can't serve 404.html
python3 qa/measure.py > qa/measurements.json
python3 qa/imagecheck.py
```

**Takeaway:** the site is in good shape. One genuine wrong-asset bug (`logo.png` on 11 pages) and one
over-tall hero on `/support/faqs` are the only defects that change what a visitor sees. The dramatic
mobile breakage in the first capture pass was a Chrome window-size artifact and should not be actioned.

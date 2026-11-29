import json
from playwright.sync_api import sync_playwright

BASE = "http://localhost:8788"

PROBE = """
() => {
  const out = {};
  const vw = window.innerWidth, vh = window.innerHeight;
  out.viewport = [vw, vh];
  // every fixed/sticky element, with what it covers
  out.fixed = [...document.querySelectorAll('body *')].filter(el => {
      const cs = getComputedStyle(el);
      return (cs.position === 'fixed' || cs.position === 'sticky') && el.offsetHeight > 10;
    }).map(el => {
      const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
      return {cls: String(el.className).slice(0,40), pos: cs.position, z: cs.zIndex,
              top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height),
              w: Math.round(r.width), coversPct: +( (r.height/vh)*100 ).toFixed(1),
              txt: (el.innerText||'').replace(/\\s+/g,' ').trim().slice(0,60)};
    });
  // section-level map of main content: find big vertical gaps
  const main = document.querySelector('main') || document.body;
  const kids = [...main.children].map(el => {
    const r = el.getBoundingClientRect();
    return {tag: el.tagName.toLowerCase(), cls: String(el.className).slice(0,45),
            top: Math.round(r.top), h: Math.round(r.height),
            txt: (el.innerText||'').replace(/\\s+/g,' ').trim().slice(0,70)};
  });
  out.mainKids = kids;
  // largest empty vertical run between visible text blocks inside main
  out.mainHeight = Math.round(main.getBoundingClientRect().height);
  // FAQ specific: how many question-like elements and their positions
  out.faqItems = [...document.querySelectorAll('details, [class*=faq] h2, [class*=faq] h3, .accordion, dl dt, summary')]
    .map(el => { const r = el.getBoundingClientRect();
      return {tag: el.tagName.toLowerCase(), cls: String(el.className).slice(0,40),
              top: Math.round(r.top), h: Math.round(r.height),
              txt: (el.innerText||el.textContent||'').replace(/\\s+/g,' ').trim().slice(0,60)}; }).slice(0,14);
  // images: size, natural size, and the src basename
  out.images = [...document.images].map(i => {
    const r = i.getBoundingClientRect();
    return {src: (i.currentSrc||i.src).split('/').pop(), alt: (i.alt||'').slice(0,40),
            dispW: Math.round(r.width), dispH: Math.round(r.height),
            natW: i.naturalWidth, natH: i.naturalHeight,
            top: Math.round(r.top), complete: i.complete};
  });
  return out;
}
"""

TARGETS = [("/support/faqs", "desktop", 1440, 900), ("/support/faqs", "mobile", 390, 844),
           ("/products", "desktop", 1440, 900), ("/about", "desktop", 1440, 900),
           ("/testimonials", "desktop", 1440, 900), ("/", "mobile", 390, 844)]

res = {}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    for route, label, w, h in TARGETS:
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(BASE + route, wait_until="load", timeout=30000)
        pg.wait_for_timeout(600)
        res[f"{route} [{label}]"] = pg.evaluate(PROBE)
        ctx.close()
    b.close()
print(json.dumps(res, indent=1))

import json, sys, pathlib
from playwright.sync_api import sync_playwright

BASE = "http://localhost:8788"
OUT = pathlib.Path("/Users/johnny5/Projects/10-8-video-redesign/site/qa/screens")
OUT.mkdir(parents=True, exist_ok=True)

ROUTES = ["/", "/products", "/products/arsenal-mk2-body-camera", "/products/arsenal-in-car",
"/compare/axon-alternative-for-small-agencies", "/why-no-contracts", "/support", "/support/faqs",
"/contact", "/order", "/about", "/agency-deployments",
"/agency-deployments/scottsboro-police-department-body-camera-deployment", "/blog",
"/blog/the-power-of-body-cameras-in-de-escalation", "/testimonials", "/privacy", "/does-not-exist"]

VIEWPORTS = [("desktop", 1440, 900), ("mobile", 390, 844)]

MEASURE = """
() => {
  const de = document.documentElement;
  const vw = window.innerWidth;
  const out = {};
  out.innerWidth = vw;
  out.docScrollWidth = de.scrollWidth;
  out.docClientWidth = de.clientWidth;
  out.overflow = de.scrollWidth - de.clientWidth;
  out.htmlOverflowX = getComputedStyle(de).overflowX;
  out.bodyOverflowX = getComputedStyle(document.body).overflowX;
  // elements that genuinely stick out past the viewport
  const offenders = [];
  document.querySelectorAll('body *').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && r.height > 0 && r.right > vw + 1.5) {
      offenders.push({tag: el.tagName.toLowerCase(),
        cls: (typeof el.className === 'string' ? el.className : '').trim().slice(0,60),
        right: Math.round(r.right), width: Math.round(r.width)});
    }
  });
  out.offendersCount = offenders.length;
  out.offenders = offenders.slice(0, 8);
  // header controls
  const hdr = document.querySelector('header');
  out.header = !!hdr;
  if (hdr) {
    const hb = hdr.getBoundingClientRect();
    out.headerHeight = Math.round(hb.height);
    const btns = [...hdr.querySelectorAll('button, a')]
      .filter(b => { const r = b.getBoundingClientRect(); return r.width > 0 && r.height > 0; })
      .map(b => ({txt: (b.innerText||b.getAttribute('aria-label')||'').trim().slice(0,28),
                  right: Math.round(b.getBoundingClientRect().right),
                  visible: b.getBoundingClientRect().right <= vw + 1}));
    out.headerControls = btns.slice(0, 12);
    out.headerControlsVisible = btns.filter(b => b.visible).map(b => b.txt);
    out.headerControlsClipped = btns.filter(b => !b.visible).map(b => b.txt);
  }
  // hamburger / menu toggle detection
  const toggle = document.querySelector('[aria-expanded], .menu-toggle, .nav-toggle, [class*=hamburger], [class*=burger], button[aria-controls]');
  out.menuToggle = toggle ? {tag: toggle.tagName.toLowerCase(),
     cls: String(toggle.className).slice(0,50),
     vis: toggle.offsetParent !== null,
     txt: (toggle.innerText||toggle.getAttribute('aria-label')||'').trim().slice(0,30),
     right: Math.round(toggle.getBoundingClientRect().right)} : null;
  // desktop nav links visible?
  out.visibleNavLinks = [...document.querySelectorAll('header nav a, nav a')]
     .filter(a => { const r = a.getBoundingClientRect(); return r.width>0 && r.height>0 && r.right <= vw+1; })
     .map(a => a.innerText.trim().slice(0,20)).slice(0,10);
  // sticky bottom bar
  let sticky = null;
  document.querySelectorAll('body *').forEach(el => {
    const cs = getComputedStyle(el);
    if (cs.position === 'fixed' && el.offsetHeight > 24) {
      const r = el.getBoundingClientRect();
      if (r.bottom >= window.innerHeight - 120) {
        sticky = {h: Math.round(r.height), top: Math.round(r.top), right: Math.round(r.right),
                  text: (el.innerText||'').replace(/\\s+/g,' ').trim().slice(0,70),
                  overflowsRight: r.right > vw + 1, cls: String(el.className).slice(0,40)};
      }
    }
  });
  out.stickyBottom = sticky;
  // footer
  const f = document.querySelector('footer');
  out.footer = !!f;
  if (f) out.footerLinks = f.querySelectorAll('a').length;
  // images
  const imgs = [...document.images];
  out.imgTotal = imgs.length;
  out.imgBroken = imgs.filter(i => i.complete && i.naturalWidth === 0)
      .map(i => (i.currentSrc||i.src).split('/').pop()).slice(0,8);
  out.imgBrokenCount = imgs.filter(i => i.complete && i.naturalWidth === 0).length;
  out.imgZeroSized = imgs.filter(i => i.getBoundingClientRect().width < 2).length;
  // body text + colors
  out.bodyTextLen = document.body.innerText.trim().length;
  out.bodyColor = getComputedStyle(document.body).color;
  out.bodyBg = getComputedStyle(document.body).backgroundColor;
  out.h1 = (document.querySelector('h1')||{}).innerText || null;
  out.title = document.title;
  return out;
}
"""

results = []
with sync_playwright() as p:
    _launch = None
    for kw in ({"channel": "chrome"}, {}, {"executable_path": "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}):
        try:
            browser = p.chromium.launch(**kw)
            _launch = kw
            break
        except Exception as e:
            print("launch failed", kw, str(e)[:120], file=sys.stderr)
    if browser is None:
        raise SystemExit("no browser")
    print("launched with", _launch, file=sys.stderr)

    for label, w, h in VIEWPORTS:
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        page = ctx.new_page()
        for route in ROUTES:
            slug = route.strip("/").replace("/", "-") or "home"
            fname = f"{slug}-{label}.png"
            rec = {"route": route, "viewport": label, "width": w, "file": fname}
            try:
                page.goto(BASE + route, wait_until="load", timeout=30000)
                page.wait_for_timeout(700)
                page.screenshot(path=str(OUT / fname), full_page=False)
                rec.update(page.evaluate(MEASURE))
                rec["status"] = "ok"
            except Exception as e:
                rec["status"] = "error: " + str(e)[:200]
            results.append(rec)
        ctx.close()
    browser.close()

print(json.dumps(results, indent=1))

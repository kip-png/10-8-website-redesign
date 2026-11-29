import json
from playwright.sync_api import sync_playwright

BASE = "http://localhost:8788"
ROUTES = ["/", "/products", "/products/arsenal-mk2-body-camera", "/products/arsenal-in-car",
"/compare/axon-alternative-for-small-agencies", "/why-no-contracts", "/support", "/support/faqs",
"/contact", "/order", "/about", "/agency-deployments",
"/agency-deployments/scottsboro-police-department-body-camera-deployment", "/blog",
"/blog/the-power-of-body-cameras-in-de-escalation", "/testimonials", "/privacy", "/does-not-exist"]

CHECK = """
() => [...document.images].map(i => {
  const r = i.getBoundingClientRect();
  return {src: (i.currentSrc||i.src).split('/').pop(), complete: i.complete,
          natW: i.naturalWidth, natH: i.naturalHeight,
          loading: i.getAttribute('loading'), dispW: Math.round(r.width), dispH: Math.round(r.height)};
})
"""

rows = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    for label, w, h in [("desktop", 1440, 900), ("mobile", 390, 844)]:
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg = ctx.new_page()
        for route in ROUTES:
            pg.goto(BASE + route, wait_until="load", timeout=30000)
            # scroll through the whole document to trigger every lazy image
            pg.evaluate("""async () => {
                const step = window.innerHeight;
                for (let y = 0; y < document.body.scrollHeight; y += step) {
                  window.scrollTo(0, y);
                  await new Promise(r => setTimeout(r, 120));
                }
                window.scrollTo(0, 0);
                await new Promise(r => setTimeout(r, 1200));
            }""")
            pg.wait_for_timeout(1200)
            imgs = pg.evaluate(CHECK)
            broken = [i for i in imgs if i["complete"] and i["natW"] == 0]
            never = [i for i in imgs if not i["complete"]]
            zero = [i for i in imgs if i["natW"] > 0 and i["dispW"] < 2]
            rows.append({"route": route, "vp": label, "total": len(imgs),
                         "broken": broken, "never_loaded": never, "zero_sized": zero})
        ctx.close()
    b.close()

bad = 0
for r in rows:
    flag = ""
    if r["broken"] or r["never_loaded"] or r["zero_sized"]:
        flag = "  <<< PROBLEM"; bad += 1
    print(f'{r["route"][:52]:54} {r["vp"]:8} n={r["total"]:<3} broken={len(r["broken"])} never={len(r["never_loaded"])} zero={len(r["zero_sized"])}{flag}')
    for i in r["broken"]: print("      BROKEN:", i)
    for i in r["never_loaded"]: print("      NEVER LOADED:", i)
    for i in r["zero_sized"]: print("      ZERO-SIZED:", i)
print()
print("routes with image problems:", bad, "/", len(rows))
json.dump({"rows": rows}, open("/Users/johnny5/Projects/10-8-video-redesign/site/qa/imagecheck.json", "w"), indent=1)

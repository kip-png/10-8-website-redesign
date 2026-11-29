#!/bin/bash
# Screenshot every route at desktop + mobile viewport
set -u
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BASE="http://localhost:8788"
OUT="/Users/johnny5/Projects/10-8-video-redesign/site/qa/screens"
mkdir -p "$OUT"

ROUTES=(
  "/"
  "/products"
  "/products/arsenal-mk2-body-camera"
  "/products/arsenal-in-car"
  "/compare/axon-alternative-for-small-agencies"
  "/why-no-contracts"
  "/support"
  "/support/faqs"
  "/contact"
  "/order"
  "/about"
  "/agency-deployments"
  "/agency-deployments/scottsboro-police-department-body-camera-deployment"
  "/blog"
  "/blog/the-power-of-body-cameras-in-de-escalation"
  "/testimonials"
  "/privacy"
  "/does-not-exist"
)

shot() {
  local route="$1" label="$2" w="$3" h="$4"
  local slug
  slug=$(echo "$route" | sed 's|^/||; s|/$||; s|/|-|g')
  [ -z "$slug" ] && slug="home"
  local file="$OUT/${slug}-${label}.png"
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --no-sandbox \
    --force-device-scale-factor=1 \
    --screenshot="$file" --window-size="$w,$h" \
    --virtual-time-budget=4000 \
    "$BASE$route" > /dev/null 2>&1
  if [ -s "$file" ]; then
    echo "OK   $(basename "$file") $(stat -f%z "$file") bytes"
  else
    echo "FAIL $file"
  fi
}

count=0
for r in "${ROUTES[@]}"; do
  shot "$r" "desktop" 1440 900
  shot "$r" "mobile" 390 844
  count=$((count+1))
done
echo "---"
echo "routes: $count"
ls -1 "$OUT"/*.png | wc -l | xargs echo "png files:"

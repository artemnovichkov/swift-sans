#!/bin/sh
# Puts the demo page and the fonts it needs into build/site.
set -e
cd "$(dirname "$0")/.."
rm -rf build/site
mkdir -p build/site/fonts
cp site/index.html docs/og.png OFL.txt build/site/
cp "fonts/woff2/SwiftSans[wght].woff2" build/site/fonts/SwiftSans.woff2
cp "vendor/JetBrainsMono/JetBrainsMono[wght].ttf" build/site/fonts/JetBrainsMono.ttf

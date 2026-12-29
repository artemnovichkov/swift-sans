#!/bin/sh
# Puts the demo page and the fonts it needs into build/site.
set -e
cd "$(dirname "$0")/.."
rm -rf build/site
mkdir -p build/site/fonts
cp docs/og.png OFL.txt build/site/
version=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' scripts/build.py)
download="https://github.com/artemnovichkov/swift-sans/releases/download/$version/SwiftSans-$version.zip"
sed -e "s|<!--version-->|$version|" -e "s|class=\"main\" href=\"[^\"]*\"|class=\"main\" href=\"$download\"|" site/index.html > build/site/index.html
cp "fonts/woff2/SwiftSans[wght].woff2" build/site/fonts/SwiftSans.woff2
cp "vendor/JetBrainsMono/JetBrainsMono[wght].ttf" build/site/fonts/JetBrainsMono.ttf

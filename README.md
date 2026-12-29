# Swift Sans

[![Release](https://img.shields.io/github/v/release/artemnovichkov/swift-sans)](https://github.com/artemnovichkov/swift-sans/releases/latest)
[![Swift 6.4](https://img.shields.io/badge/Swift-6.4-F05138?logo=swift&logoColor=white)](#what-it-understands)
[![License: OFL 1.1](https://img.shields.io/badge/License-OFL_1.1-blue)](OFL.txt)

A font that highlights Swift syntax by itself. No editor plugin, no JavaScript, no `<span>`s: the tokenizer is written in OpenType rules and lives inside the font file.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/preview-dark.png">
  <img alt="Swift code coloured by the Swift Sans font" src="docs/preview-light.png">
</picture>

The picture is a single plain-text `<pre>` rendered in Chromium ([source](docs/preview.html)).

Based on [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) 2.305, including its ligatures. Despite the name, it is monospaced.

**[Try it live](https://artemnovichkov.github.io/swift-sans/)** · **[Download the latest release](https://github.com/artemnovichkov/swift-sans/releases/latest)** · [Use it](#use-it) · [What it understands](#what-it-understands) · [What it cannot do](#what-it-cannot-do) · [How it works](#how-it-works)

## Use it

**On the web**

```css
@font-face {
  font-family: "Swift Sans";
  src: url("SwiftSans[wght].woff2") format("woff2");
  font-weight: 100 800;
}
@font-palette-values --swift-dark {
  font-family: "Swift Sans";
  base-palette: 1;
}
pre { font-family: "Swift Sans"; white-space: pre; tab-size: 4; }
@media (prefers-color-scheme: dark) {
  pre { font-palette: --swift-dark; }
}
```

Any colour can be changed with `override-colors`. Everything else, such as variable names and operators, takes the CSS `color`.

| # | Colours | # | Colours |
|---|---|---|---|
| 0 | keywords | 6 | `MARK:`, `TODO:`, `FIXME:` |
| 1 | types | 7 | attributes, `$0` |
| 2 | strings, regexes | 8 | directives, macros |
| 3 | escapes, `\( )` | 9 | functions |
| 4 | numbers | 10 | members |
| 5 | comments | | |

**On the desktop**, install files from [`fonts/ttf`](fonts/ttf): either the variable ones (`[wght]`) or the static ones, not both, because they share names. Most apps cannot switch palettes, so there are two families: **Swift Sans** for light backgrounds and **Swift Sans Dark** for dark ones. The app has to support both colour glyphs (`COLR`) and contextual alternates (`calt`). HarfBuzz, Chromium, WebKit and Core Text (macOS 27, and iOS 27 in the simulator) have been tested so far; reports about Keynote and others are welcome.

**In an iOS or macOS app**, add the files to `UIAppFonts` (`ATSApplicationFontsPath` on macOS) and pick a family by colour scheme. Keep long lines from wrapping, or they [lose their colours](#what-it-cannot-do).

```swift
ScrollView(.horizontal) {
    Text(code)
        .font(.custom(colorScheme == .dark ? "SwiftSansDark-Regular" : "SwiftSans-Regular", size: 15))
        .fixedSize()
}
```

`Text`, `TextEditor`, `TextField`, `UILabel` and `UITextView` all show the colours on iOS 27 (simulator).

- **Typing:** iOS turns `"` into `“`, which is not Swift. Use `.keyboardType(.asciiCapable)` with `.autocorrectionDisabled()`, or `smartQuotesType = .no` in UIKit.
- **Bold and italic** need their own files. Other weights need the variable files.
- **`foregroundStyle`** only changes what the font leaves plain, such as variable names.
- **Speed:** drawing 50 lines took about 26 ms in the simulator, against 4 ms for Menlo. Fine for samples, but a big editor may feel it.

For your own colours, edit [`scripts/palette.py`](scripts/palette.py) and [build](#build) the font.

## What it understands

The keyword table covers all 206 keywords in the grammar of **Swift 6.4.4** ([swift-syntax](https://github.com/swiftlang/swift-syntax)), and a test fails if one is missing.

- Reserved words, but not as members (`x.default`), argument labels (`in: city`) or raw identifiers (`` `default` ``)
- Contextual words only where they act as keywords: `open class` but not `open(file)`, `[3 of Int]`, `private(set)`, `nonisolated(nonsending)`, `consume x`, `throws(MyError)`
- Strings with escapes, `\( )` with code, nested parentheses and nested strings; `#"raw"#` and `##"raw"##`
- Regex literals `/…/` and `#/…/#`, told apart from division
- Line comments and nested `/* /* */ */`; `MARK:`, `TODO:`, `FIXME:`
- Attributes, macros, compiler directives, availability (`anyAppleOS 27`), types, calls, members, `$0`, all number formats

A few words that only mean something inside an attribute's arguments, such as `renamed:`, are deliberately left plain.

### How accurate is it?

Compared with [tree-sitter-swift](https://github.com/alex-pinkus/tree-sitter-swift) on 165,000 non-blank lines of Alamofire, swift-collections, swift-nio and The Composable Architecture, **98.1% of lines** match completely, counting comments, strings, keywords and numbers. Types, calls and members are not scored. Neither are files with non-ASCII text, or files tree-sitter fails to parse. Run it on your own code:

```sh
python3 tests/accuracy.py path/to/Sources
```

## What it cannot do

Text is shaped one line at a time, and a font has no memory between lines.

- **Multi-line `"""` strings and `/* */` comments** are not recognised past their first line. The exception is a string line with `\( )`, which is coloured from that point on.
- **Wrapped lines** start over too. Turn wrapping off and let long lines scroll.
- **Changes of script or font inside a line** make browsers start over. After Cyrillic, CJK or an emoji the context is lost, so the rest of a comment turns plain, or a closing quote is taken for an opening one. Accented Latin is fine. In iOS apps an emoji does this, Cyrillic does not.
- **Tabs in the middle of a line** do the same in browsers. Leading tabs are fine.
- **`letter-spacing`** other than 0 turns highlighting off in browsers.
- **Meaning** is out of reach. An upper-case name is a type and a name before `(` is a function, whatever it really is.
- Nesting is finite: four levels of parentheses inside `\( )`, three of comments, one of strings within interpolation.

## How it works

A font has no variables, so the state is kept in the glyphs. Every character has invisible twins, one per state: "inside a string", "inside an interpolation, two parentheses deep", and so on. One left-to-right lookup checks which twin the previous character became and picks the twin for the current one, which makes it a finite automaton. The twins are then swapped for coloured glyphs, and simpler lookups find words in the code that is left. Function names are found by a right-to-left lookup that starts at `(`.

The rules are generated by [`scripts/features.py`](scripts/features.py).

## Build

```sh
pip install -r requirements.txt
python3 scripts/build.py          # fonts/
python3 -m pytest tests           # needs the built fonts
node scripts/preview.js           # docs/*.png, needs Playwright
scripts/site.sh                   # build/site, the demo page
```

## License

[SIL Open Font License 1.1](OFL.txt). Outlines © The JetBrains Mono Project Authors.

An unofficial project, not affiliated with or endorsed by Apple or JetBrains. Swift is a trademark of Apple Inc.

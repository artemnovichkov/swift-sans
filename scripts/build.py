#!/usr/bin/env python3
"""Builds Swift Sans from JetBrains Mono: python3 scripts/build.py"""
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.reorderGlyphs import reorderGlyphs
from fontTools.ttLib.tables import otTables
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent

import features
from palette import CATEGORIES, DARK, LIGHT

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "vendor/JetBrainsMono", ROOT / "fonts"
VERSION = "0.1.0"
SOURCES = {
    "JetBrainsMono[wght].ttf": "{}[wght]", "JetBrainsMono-Italic[wght].ttf": "{}-Italic[wght]",
    "JetBrainsMono-Regular.ttf": "{}-Regular", "JetBrainsMono-Bold.ttf": "{}-Bold",
    "JetBrainsMono-Italic.ttf": "{}-Italic", "JetBrainsMono-BoldItalic.ttf": "{}-BoldItalic",
}
CODE_COLOURS = ("keyword", "type", "number", "attribute", "directive", "function", "member")
TEXT_COLOURS = ("string", "comment", "mark", "plain")


def pick_glyphs(font):
    """ASCII first, then everything else one could type in a comment or a string."""
    cmap = font.getBestCmap()
    full, letters, seen = [], [], set()
    for cp in sorted(c for c in cmap if c >= 32):
        cat = unicodedata.category(chr(cp))
        if cat[0] in "MC" or 0x2500 <= cp < 0x25A0 or cp >= 0xE000 or cmap[cp] in seen:
            continue
        seen.add(cmap[cp])
        full.append(cmap[cp])
        if cat[0] == "L" or cp == 0x5F:
            letters.append(cmap[cp])
    g = features.Glyphs(cmap, full, letters)
    # glyphs that can take a code colour; keep the ASCII block whole for compact lookups
    ascii_ = set(g.ascii)
    keep = ascii_ | set(letters)
    g.code = [n for n in full if n in keep]
    return g


def add_glyphs(font, g):
    """Adds invisible state twins and coloured glyphs. Returns COLR layers."""
    glyf, hmtx = font["glyf"], font["hmtx"]
    gvar = font["gvar"] if "gvar" in font else None
    order, layers = font.getGlyphOrder()[:], {}

    def add(name, base, colour=None, visible=False):
        order.append(name)
        glyph = Glyph()
        glyph.numberOfContours = 0
        if visible and glyf[base].numberOfContours:
            # A composite of the original: also what renderers without COLR will show.
            comp = GlyphComponent()
            comp.glyphName, comp.x, comp.y, comp.flags = base, 0, 0, 0x0204
            glyph.numberOfContours, glyph.components = -1, [comp]
            if colour != "plain":
                layers[name] = [(base, CATEGORIES.index(colour))]
        glyf.glyphs[name] = glyph
        hmtx[name] = hmtx[base]
        if gvar:
            gvar.variations[name] = []

    for s in features.FULL_STATES:
        for n in g.full:
            add(f"{n}.{s}", n)
    for s in features.ESCAPABLE:
        for n in g.ascii:
            add(f"{n}.{s}e", n)
    for name, (base, _) in g.extra.items():
        add(name, base)
    for colour in TEXT_COLOURS:
        for n in g.full:
            add(f"{n}.{colour}", n, colour, True)
    for n in g.ascii:
        add(f"{n}.escape", n, "escape", True)
    for colour in CODE_COLOURS:
        for n in g.code:
            add(f"{n}.{colour}", n, colour, True)
    font.setGlyphOrder(order)
    glyf.glyphOrder = order
    glyf._reverseGlyphOrder = {}
    return layers


def walk(obj, seen):
    if id(obj) in seen:
        return
    seen.add(id(obj))
    if isinstance(obj, (list, tuple)):
        for o in obj:
            yield from walk(o, seen)
    elif isinstance(obj, otTables.BaseTable):
        yield obj
        for o in vars(obj).values():
            yield from walk(o, seen)


def add_features(font, fea):
    """Puts our lookups in front of the original ones, so ligatures see leftover code only."""
    old = font["GSUB"].table
    gdef = font["GDEF"]
    addOpenTypeFeaturesFromString(font, "languagesystem DFLT dflt;\n" + fea, tables=["GSUB"])
    new = font["GSUB"].table
    font["GDEF"] = gdef
    shift = len(new.LookupList.Lookup)
    for t in walk(old.LookupList, set()):
        if isinstance(t, otTables.SubstLookupRecord):
            t.LookupListIndex += shift
    ours = [r for r in new.FeatureList.FeatureRecord if r.FeatureTag == "calt"][0].Feature.LookupListIndex
    for r in old.FeatureList.FeatureRecord:
        f = r.Feature
        f.LookupListIndex = [i + shift for i in f.LookupListIndex]
        if r.FeatureTag == "calt":
            f.LookupListIndex = list(ours) + f.LookupListIndex
        f.LookupCount = len(f.LookupListIndex)
    old.LookupList.Lookup = new.LookupList.Lookup + old.LookupList.Lookup
    old.LookupList.LookupCount = len(old.LookupList.Lookup)
    font["GSUB"].table = old


def rgba(palette):
    return [tuple(int(palette[c][i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,) for c in CATEGORIES]


def rename(font, family):
    name = font["name"]
    compact = family.replace(" ", "")
    for rec in list(name.names):
        if rec.nameID in (7, 8, 11, 12):      # JetBrains' trademark, vendor and URLs
            name.names.remove(rec)
            continue
        text = str(rec)
        if rec.nameID in (1, 3, 4, 6, 16, 25):
            text = text.replace("JetBrains Mono", family).replace("JetBrainsMono", compact)
        if rec.nameID == 3:
            text = f"{VERSION};{text.split(';')[-1]}"
        if rec.nameID == 5:
            text = f"Version {VERSION}; based on JetBrains Mono 2.305"
        rec.string = text
    font["head"].fontRevision = float(VERSION.rpartition(".")[0])


def save(font, stem):
    for flavor, folder in ((None, "ttf"), ("woff2", "woff2")):
        font.flavor = flavor
        path = OUT / folder / f"{stem}.{folder}"
        path.parent.mkdir(parents=True, exist_ok=True)
        font.save(path)
        print(f"{path.relative_to(ROOT)}  {path.stat().st_size // 1024} KB")


def build(source, pattern):
    font = TTFont(SRC / source, lazy=False, recalcTimestamp=False)   # reproducible builds
    font.ensureDecompiled()
    font["post"].formatType = 3.0             # glyph names would add half a megabyte
    if "HVAR" in font:
        del font["HVAR"]                      # monospaced: advances never vary
    g = pick_glyphs(font)
    rest = [n for n in font.getGlyphOrder() if n not in set(g.full)]
    reorderGlyphs(font, rest[:1] + g.full + rest[1:])   # contiguous blocks -> tiny lookups
    fea = features.build(g)
    if source == "JetBrainsMono-Regular.ttf":
        (ROOT / "build").mkdir(exist_ok=True)
        (ROOT / "build/swift.fea").write_text(fea)    # for reading and debugging
    layers = add_glyphs(font, g)
    add_features(font, fea)
    font["COLR"] = buildCOLR(layers, version=0, glyphMap=font.getReverseGlyphMap())
    for family, first, second in (("Swift Sans", LIGHT, DARK), ("Swift Sans Dark", DARK, LIGHT)):
        # No light/dark type flags: with them Core Text follows the system appearance, not the
        # background, and draws Swift Sans in dark colours on white when macOS is in dark mode.
        font["CPAL"] = buildCPAL([rgba(first), rgba(second)])
        if family.endswith("Dark"):
            for rec in font["name"].names:
                if rec.nameID in (1, 3, 4, 6, 16, 25):
                    rec.string = str(rec).replace("Swift Sans", "Swift Sans Dark").replace("SwiftSans", "SwiftSansDark")
        else:
            rename(font, family)
        save(font, pattern.format(family.replace(" ", "")))


if __name__ == "__main__":
    only = sys.argv[1:]
    jobs = [i for i in SOURCES.items() if not only or i[0] in only]
    with ProcessPoolExecutor() as pool:
        list(pool.map(build, *zip(*jobs)))

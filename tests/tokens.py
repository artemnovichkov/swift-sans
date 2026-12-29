"""Shapes text with HarfBuzz and reports the colour category every character received."""
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from palette import CATEGORIES  # noqa: E402


class Tokenizer:
    def __init__(self, path=ROOT / "fonts/ttf/SwiftSans-Regular.ttf"):
        colr = TTFont(path)["COLR"]
        f = TTFont(path)
        self.colour = {f.getGlyphID(n): CATEGORIES[ls[0].colorID] for n, ls in colr.ColorLayers.items()}
        self.font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))

    def categories(self, line):
        buf = hb.Buffer()
        buf.add_str(line)
        buf.guess_segment_properties()
        buf.script, buf.direction = "latn", "ltr"
        hb.shape(self.font, buf)
        cats = [None] * len(line)
        for info in buf.glyph_infos:
            cats[info.cluster] = self.colour.get(info.codepoint)
        return cats

    def tokens(self, line):
        """[(text, category)] for coloured stretches; spaces never split or start one."""
        out = []
        for ch, cat in zip(line, self.categories(line)):
            if ch == " ":
                if out:
                    out[-1][0] += ch
            elif out and out[-1][1] == cat:
                out[-1][0] += ch
            else:
                out.append([ch, cat])
        return [(t.strip(), c) for t, c in out if c]


if __name__ == "__main__":
    t = Tokenizer()
    for line in sys.stdin.read().splitlines():
        print(line)
        print("   ", "  ".join(f"{a}‹{b}›" for a, b in t.tokens(line)))

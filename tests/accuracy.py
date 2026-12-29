#!/usr/bin/env python3
"""Compares the font with a real parser: python3 tests/accuracy.py DIR...

Needs tree-sitter and tree-sitter-swift. Every non-space character of every .swift file is
labelled comment / string / keyword / number / code by both sides. Files tree-sitter cannot
parse cleanly are skipped, since it would not be a reference there.
"""
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import tree_sitter_swift
from tree_sitter import Language, Parser

from tokens import Tokenizer
import swift_keywords as kw

PARSER = Parser(Language(tree_sitter_swift.language()))
STRING = {"line_string_literal", "multi_line_string_literal", "raw_string_literal", "regex_literal"}
COMMENT = {"comment", "multiline_comment"}
NUMBER = {"integer_literal", "real_literal", "hex_literal", "bin_literal", "oct_literal"}
FONT = {"escape": "string", "mark": "comment"}
RESERVED = set(kw.RESERVED + kw.VALUES)
# tree-sitter gives some keywords a named node, or calls them identifiers
ALWAYS = {"Self", "self", "init", "nil", "Any", "Type", "super", "throws", "rethrows", "_read", "_modify"}
# Colouring these is a matter of taste rather than grammar, so they are not scored.
UNSCORED = set(kw.PLATFORMS + kw.AVAILABILITY_FLAG + kw.CONDITIONS)
KINDS = ("comment", "string", "keyword", "number")


def label(node, src, out):
    t = node.type
    kind = None
    if t in COMMENT:
        kind = "comment"
    elif t in STRING:
        kind = "string"
    elif t in NUMBER:
        kind = "number"
    elif t in ("interpolated_expression",):
        kind = "code"
    elif t in ("self_expression", "super_expression", "boolean_literal", "nil"):
        kind = "keyword"
    elif t in ("attribute", "directive", "macro_invocation"):
        kind = "code"
    elif not node.children and (text := src[node.start_byte:node.end_byte].decode()) in RESERVED | ALWAYS | UNSCORED:
        kind = ("unscored" if text in UNSCORED else
                "keyword" if text in ALWAYS or t != "simple_identifier" else None)
    elif not node.is_named and t.isalpha() and src[node.start_byte:node.end_byte] == t.encode():
        kind = "keyword"
    if kind:
        out[node.start_byte:node.end_byte] = [kind] * (node.end_byte - node.start_byte)
    if t not in COMMENT:
        for c in node.children:
            label(c, src, out)


def check(paths):
    sys.setrecursionlimit(20000)
    font = Tokenizer()
    n, tp, ref, got = Counter(), Counter(), Counter(), Counter()
    misses, sample = Counter(), {}
    for path in paths:
        src = path.read_bytes()
        tree = PARSER.parse(src)
        if tree.root_node.has_error or not src.isascii():
            n["skipped"] += 1
            continue
        n["files"] += 1
        want = ["code"] * len(src)
        label(tree.root_node, src, want)
        pos = 0
        for line in src.decode().split("\n"):
            cats, bad = font.categories(line) if line else [], False
            for i, ch in enumerate(line):
                w = want[pos + i]
                if ch.isspace() or w == "unscored":
                    continue
                c = FONT.get(cats[i], cats[i])
                c = c if c in KINDS else "code"
                n["chars"] += 1
                ref[w] += 1
                got[c] += 1
                if w == c:
                    tp[w] += 1
                else:
                    if not bad:
                        word = re.match(r"\w+|.", line[i:])[0]
                        misses[w, c, word] += 1
                        sample[w, c, word] = line.strip()[:110]
                    bad = True
            if line.strip():
                n["lines"] += 1
                n["clean"] += not bad
            pos += len(line) + 1
    return n, tp, ref, got, misses, sample


def main(dirs):
    paths = sorted(p for d in dirs for p in Path(d).rglob("*.swift"))
    jobs = os.cpu_count() or 1
    with ProcessPoolExecutor(jobs) as pool:
        parts = list(pool.map(check, [paths[i::jobs * 4] for i in range(jobs * 4)]))
    n, tp, ref, got, misses = (sum((p[k] for p in parts), Counter()) for k in range(5))
    sample = {k: v for p in parts for k, v in p[5].items()}
    print(f"{n['files']} files ({n['skipped']} skipped), {n['lines']} lines, {n['chars']} characters")
    print(f"characters that agree: {sum(tp.values()) / n['chars']:.2%}")
    print(f"lines that agree fully: {n['clean'] / n['lines']:.2%}")
    for k in KINDS:
        print(f"  {k:8} precision {tp[k] / max(1, got[k]):.2%}  recall {tp[k] / max(1, ref[k]):.2%}")
    print("most common first difference on a line (parser, font, word):")
    for m, c in misses.most_common(40):
        print(f"  {c:5} {' '.join(m):32} {sample[m]}")


if __name__ == "__main__":
    main(sys.argv[1:])

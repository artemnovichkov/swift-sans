#!/usr/bin/env python3
"""Looks for a new stable Swift release: python3 scripts/check_swift.py [--write] [TAG]

Compares the keywords in swift-syntax with tests/swift-keywords.txt. The last line printed is
"UP TO DATE" or "UPDATE NEEDED". --write stores the new list, so the tests show what is missing.
Betas and snapshots are ignored.
"""
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO = "swiftlang/swift-syntax"
SPEC = "CodeGeneration/Sources/SyntaxSupport/KeywordSpec.swift"
FILE = Path(__file__).resolve().parent.parent / "tests/swift-keywords.txt"


def version(tag):
    return tuple(int(n) for n in re.findall(r"\d+", tag))


def known():
    header, *words = FILE.read_text().split("\n")
    return header.lstrip("# "), {w for w in words if w}


def latest():
    refs = subprocess.run(["git", "ls-remote", "--tags", f"https://github.com/{REPO}", "swift-*-RELEASE"],
                          check=True, capture_output=True, text=True).stdout
    return max(re.findall(r"refs/tags/(swift-[\d.]+-RELEASE)$", refs, re.M), key=version)


def keywords(tag):
    with urllib.request.urlopen(f"https://raw.githubusercontent.com/{REPO}/{tag}/{SPEC}", timeout=30) as r:
        source = r.read().decode()
    words = re.findall(r'return KeywordSpec\(\s*"(\w+)"', source)
    if len(words) < 150 or len(words) != source.count("return KeywordSpec("):
        sys.exit(f"{SPEC} has a new format in {tag}: fix keywords() in {Path(__file__).name}")
    return set(words)


def main(args):
    tags = [a for a in args if a != "--write"]
    old_tag, old = known()
    new_tag = tags[0] if tags else latest()
    new = keywords(new_tag)
    print(f"supported: {old_tag}, {len(old)} keywords\nlatest:    {new_tag}, {len(new)} keywords")
    print("added:    ", *sorted(new - old) or "-")
    print("removed:  ", *sorted(old - new) or "-")
    # A patch release with the same keywords needs nothing; a new minor one is worth a look.
    needed = new != old or version(new_tag)[:2] > version(old_tag)[:2]
    if needed and "--write" in args:
        FILE.write_text("\n".join([f"# {new_tag}", *sorted(new)]) + "\n")
    print("UPDATE NEEDED" if needed else "UP TO DATE")


if __name__ == "__main__":
    main(sys.argv[1:])

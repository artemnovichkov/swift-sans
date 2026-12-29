import sys
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).parent))
from tokens import ROOT, Tokenizer
import check_swift
import swift_keywords as kw

FONTS = sorted((ROOT / "fonts/ttf").glob("*.ttf"))
font = Tokenizer()

# source line -> every coloured stretch, in order
CASES = {
    "let x = 0xFF_FF + 1.5e-3": "let:keyword 0xFF_FF:number 1.5e-3:number",
    "for i in 0..<self.count {}": "for:keyword in:keyword 0:number self:keyword count:member",
    "func move(for item: T, in x: Int)": "func:keyword move:function T:type Int:type",
    "x.default; .init(); T.self": "default:member init:keyword T:type self:keyword",
    "let `default` = 1": "let:keyword 1:number",
    'f("a", "") // "b"': 'f:function "a":string "":string // "b":comment',
    r'"a\\" + "b"': r'"a:string \\:escape ":string "b":string',
    r'"\(f("x", (1)))!"': r'":string \(:escape f:function "x":string 1:number ):escape !":string',
    r'#"a "q" \n \#(x) b"# + y': r'#"a "q" \n:string \#(:escape ):escape b"#:string',
    r'#"a\#nb\#"c\n"#': r'#"a:string \#n:escape b:string \#":escape c\n"#:string',
    r'#"\#u{41}\#\"# + y': r'#":string \#u{41}\#\:escape "#:string',
    r'##"a\##nb\#n"## + y': r'##"a:string \##n:escape b\#n"##:string',
    '##"a"#b"## + y': '##"a"#b"##:string',
    'let s = """': 'let:keyword """:string',
    r'  see \(name) for let': r'\(:escape ):escape for let:string',
    "/* a /* b */ c */ let": "/* a /* b */ c */:comment let:keyword",
    "x /*/ y */ + z": "/*/ y */:comment",
    "// MARK: - Views": "//:comment MARK: - Views:mark",
    "let r = /a+b/, q = a / b / c": "let:keyword /a+b/:string",
    "#/x/y/#; reduce(1, /)": "#/x/y/#:string reduce:function 1:number",
    "[3 of Int]": "3:number of:keyword Int:type",
    "using @MainActor": "using:keyword @MainActor:attribute",
    "#expect(a)": "#expect:directive",
    "@C @diagnose(X, as: error)": "@C @diagnose:attribute X:type",
    "struct S: ~Sendable {}": "struct:keyword S:type Sendable:type",
    "if #available(anyAppleOS 27, *)": "if:keyword #available:directive anyAppleOS:keyword 27:number",
    "@available(*, deprecated)": "@available:attribute deprecated:keyword",
    "nonisolated(nonsending) func f() async": "nonisolated:keyword nonsending:keyword func:keyword f:function async:keyword",
    "private(set) var a: some P": "private:keyword set:keyword var:keyword some:keyword P:type",
    "xs.insert(set); actor = open": "insert:function",
    "return unsafe $0": "return unsafe:keyword $0:attribute",
}


@pytest.mark.parametrize("line", CASES)
def test_tokens(line):
    assert " ".join(f"{t}:{c}" for t, c in font.tokens(line)) == CASES[line]


@pytest.mark.parametrize("path", FONTS, ids=lambda p: p.name)
def test_every_file_behaves_the_same(path):
    other = Tokenizer(path)
    for line in CASES:
        assert other.categories(line) == font.categories(line), line


@pytest.mark.parametrize("path", FONTS, ids=lambda p: p.name)
def test_palettes_have_no_appearance_flags(path):
    # Core Text would pick a palette by the system appearance and ignore the family
    assert not any(getattr(TTFont(path)["CPAL"], "paletteTypes", []))


def test_every_keyword_of_the_grammar_is_classified():
    assert check_swift.known()[1] - kw.ALL == set()


def test_docs_name_the_supported_swift():
    tag, words = check_swift.known()
    version = tag.split("-")[1]
    readme = (ROOT / "README.md").read_text()
    assert f"all {len(words)} keywords in the grammar of **Swift {version}**" in readme
    minor = ".".join(version.split(".")[:2])
    assert f"badge/Swift-{minor}-" in readme
    assert f"every keyword of Swift {minor}," in (ROOT / "site/index.html").read_text()


@pytest.mark.parametrize("word", sorted(set(kw.RESERVED + kw.VALUES)))
def test_reserved_words(word):
    assert font.tokens(f"{word} x")[0] == (word, "keyword")
    assert not any(c == "keyword" for c in font.categories(f"my{word} x{word}y"))

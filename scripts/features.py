"""Generates the OpenType feature code that tokenises Swift.

A font has no variables, so the tokeniser keeps its state in the glyphs themselves.
Every character has invisible twins, one per state ("inside a string", "inside an
interpolation, two parentheses deep", ...). A single left-to-right lookup looks at the
twin chosen for the previous character and picks the twin for the current one. Once the
line has been walked, the twins are swapped for coloured glyphs, and simpler passes
recognise words in what is left as plain code.
"""
import swift_keywords as kw

DEPTH = 4       # tracked parenthesis depth inside \( ... )
COMMENTS = 3    # tracked nesting of /* /* */ */

# Contexts code can be in: top level, or an interpolation of a plain/raw string.
CODE = ["0"] + [f"S{d}" for d in range(1, DEPTH + 1)] + [f"R{d}" for d in range(1, DEPTH + 1)]
STRINGS = [f"s{c}" for c in CODE]
FULL_STATES = ([f"c{c}" for c in CODE if c != "0"] + STRINGS + ["r1", "r2", "x1", "x2", "bt", "lc"]
               + [f"bc{n}" for n in range(1, COMMENTS + 1)])
ESCAPABLE = STRINGS + ["r1", "r2", "x1"]

# state -> final colour; None is plain code
FINAL = {}
for s in FULL_STATES:
    FINAL[s] = ("string" if s[0] in "srx" else "comment" if s in ("lc", "bc1", "bc2", "bc3")
                else "plain" if s == "bt" else None)


class Glyphs:
    """Names of the glyphs the features talk about.

    full:   base glyphs that may appear in comments and strings
    ascii:  the printable ASCII subset
    """
    def __init__(self, cmap, full, letters):
        self.cmap, self.full = cmap, full
        self.ascii = [cmap[c] for c in range(32, 127)]
        self.letters = letters            # may start an identifier
        self.digits = [cmap[ord(c)] for c in "0123456789"]
        self.upper = [cmap[c] for c in range(65, 91)]
        self.extra = {}                   # one-off glyph -> (base, final colour or None)

    def __call__(self, ch):
        return self.cmap[ord(ch)]

    def one(self, ch, tag, final):
        base = self(ch)
        name = f"{base}.{tag}"
        self.extra[name] = (base, final)
        return name


def cls(names):
    return "[" + " ".join(names) + "]"


def build(g):
    """Returns (fea source, {glyph: (base, colour|None)} for glyphs needed besides twins)."""
    out, singles = [], {}

    def single(name, pairs):
        """A substitution called from context; declared once."""
        if name not in singles:
            singles[name] = True
            out.append(f"lookup {name} {{")
            src, dst = zip(*pairs)
            if len(src) == 1:
                out.append(f"  sub {src[0]} by {dst[0]};")
            else:
                out.append(f"  sub {cls(src)} by {cls(dst)};")
            out.append(f"}} {name};")
        return name

    # ---- glyph classes ---------------------------------------------------------------
    F = g.full
    out.append(f"@F = {cls(F)};")
    out.append(f"@ASCII = {cls(g.ascii)};")
    for s in FULL_STATES:
        out.append(f"@F_{s} = {cls(f'{n}.{s}' for n in F)};")
    for s in ESCAPABLE:
        out.append(f"@E_{s} = {cls(f'{n}.{s}e' for n in g.ascii)};")
    for s in FULL_STATES:
        single(f"to_{s}", [(n, f"{n}.{s}") for n in F])
    for s in ESCAPABLE:
        single(f"to_{s}e", [(n, f"{n}.{s}e") for n in g.ascii])

    q, bs, sl, st, ha, lp, rp, gr, sp = (g(c) for c in "\"\\/*#()` ")

    # members of each state beyond its twins
    member = {s: [f"@F_{s}"] for s in FULL_STATES}
    for s in ESCAPABLE:
        member[s].append(f"@E_{s}")

    def put(state, ch, tag, final):
        n = g.one(ch, tag, final)
        member[state].append(n)
        return n

    close_q = {c: (g.one if c == "0" else lambda ch, t, f, c=c: put(f"c{c}", ch, t, f))
               (chr(34), f"end{c}", "string") for c in CODE}
    open_p = {k: put(f"c{k}1", "(", f"open{k}", "escape") for k in "SR"}
    back_p = {"S": put("s0", ")", "back", "escape"), "R": put("r1", ")", "backR", "escape")}
    esc_bs = {s: g.one("\\", f"b{s}", "escape") for s in ESCAPABLE}

    rules = []                      # (backtrack, input with calls, lookahead)

    def rule(back, inp, target_lookup, ahead=""):
        rules.append(f"  sub {back} {inp}' lookup {target_lookup} {ahead};")

    def one(ch, glyph):
        return single("mk_" + glyph.replace(".", "_"), [(g(ch), glyph)])

    # ---- the state machine -----------------------------------------------------------
    # 1. comments
    rule("@F_lc", "@F", "to_lc")
    end_star = {n: g.one("*", f"endc{n}", "comment") for n in range(1, COMMENTS + 1)}
    open_sl = {n: g.one("/", f"openc{n}", "comment") for n in range(1, COMMENTS + 1)}
    end_sl = g.one("/", "endc", "comment")
    for n in range(1, COMMENTS + 1):
        rule(open_sl[n], st, f"to_bc{n}")
        rule(end_star[n], sl, one("/", end_sl) if n == 1 else f"to_bc{n-1}")
        rule(f"@F_bc{n}", st, one("*", end_star[n]), sl)
        if n < COMMENTS:
            rule(f"@F_bc{n}", sl, one("/", open_sl[n + 1]), st)
        rule(f"@F_bc{n}", "@F", f"to_bc{n}")

    # 2. raw identifiers: `default`, `two words`
    end_bt = g.one("`", "endbt", "plain")
    rule("@F_bt", gr, one("`", end_bt))
    rule("@F_bt", "@F", "to_bt")

    # 3. strings, in whatever code context they were opened
    for c in CODE:
        s = f"s{c}"
        rule(esc_bs[s], "@ASCII", f"to_{s}e")
        rule(esc_bs[s], "@F", f"to_{s}")
        m = f"[{' '.join(member[s])}]"
        if c == "0":
            interp = g.one("\\", "interp", "escape")
            rule(interp, lp, one("(", open_p["S"]))
            rule(m, bs, one("\\", interp), lp)
        rule(m, q, one('"', close_q[c]))
        rule(m, bs, one("\\", esc_bs[s]))
        rule(m, "@F", f"to_{s}")

    # 4. raw strings #"..."# (with \#( ) and \#n) and ##"..."## (with \##n)
    end_hash = g.one("#", "endraw", "string")
    o1, o2, o2b = (g.one("#", t, "string") for t in ("open1", "open2", "open2b"))
    rule(o1, q, "to_r1")
    rule(o2, ha, one("#", o2b))
    rule(o2b, q, "to_r2")
    r1 = f"[{' '.join(member['r1'])}]"
    cr1, cr2 = g.one('"', "close1", "string"), g.one('"', "close2", "string")
    ch2 = g.one("#", "close2", "string")
    ib, ih = g.one("\\", "interpR", "escape"), g.one("#", "interpR", "escape")
    rule(cr1, ha, one("#", end_hash))
    rule(ib, ha, one("#", ih))
    rule(ih, lp, one("(", open_p["R"]))
    rule(r1, q, one('"', cr1), ha)
    rule(r1, bs, one("\\", ib), f"{ha} {lp}")
    r2 = f"[{' '.join(member['r2'])}]"
    eh1, eh2, eh2b = (g.one("#", t, "escape") for t in ("esc1", "esc2", "esc2b"))
    rule(esc_bs["r1"], ha, one("#", eh1))
    rule(esc_bs["r2"], ha, one("#", eh2))
    rule(eh2, ha, one("#", eh2b))
    for s, last in (("r1", eh1), ("r2", eh2b)):
        rule(last, "@ASCII", f"to_{s}e")
        rule(last, "@F", f"to_{s}")
    rule(r1, bs, one("\\", esc_bs["r1"]), ha)
    rule(r2, bs, one("\\", esc_bs["r2"]), f"{ha} {ha} {cls(n for n in g.ascii if n != lp)}")
    rule(r1, "@F", "to_r1")
    rule(cr2, ha, one("#", ch2))
    rule(ch2, ha, one("#", end_hash))
    rule(r2, q, one('"', cr2), f"{ha} {ha}")
    rule(r2, "@F", "to_r2")

    # 5. regex literals /.../ and #/.../#
    end_x = g.one("/", "endx", "string")
    ox, cx = g.one("#", "openx", "string"), g.one("/", "closex", "string")
    rule(esc_bs["x1"], "@ASCII", "to_x1e")
    rule("[@F_x1 @E_x1]", sl, one("/", end_x))
    rule("[@F_x1 @E_x1]", bs, one("\\", esc_bs["x1"]))
    rule("[@F_x1 @E_x1]", "@F", "to_x1")
    rule(ox, sl, "to_x2")
    rule(cx, ha, one("#", end_hash))
    rule("@F_x2", sl, one("/", cx), ha)
    rule("@F_x2", "@F", "to_x2")

    # 6. code inside an interpolation: count parentheses, allow nested strings
    for k in "SR":
        for d in range(1, DEPTH + 1):
            m = f"[{' '.join(member[f'c{k}{d}'])}]"
            rule(m, rp, one(")", back_p[k]) if d == 1 else f"to_c{k}{d-1}")
            rule(m, lp, f"to_c{k}{min(d + 1, DEPTH)}")
            rule(m, q, f"to_s{k}{d}")
            rule(m, "@F", f"to_c{k}{d}")

    # 7. top level: nothing to the left matters
    e0 = one('"', close_q["0"])
    triple = " ".join(f"{q}' lookup {e0}" for _ in range(3))
    for n in (2, 1, 0):
        hashes = " ".join(f"{ha}' lookup {one('#', end_hash)}" for _ in range(n))
        rules.append(f"  sub {hashes} {triple};")
    rule("", sl, "to_lc", sl)
    rule("", sl, one("/", open_sl[1]), st)
    rules.append(f"  sub {st}' lookup {single('to_star_end', [(st, end_star[1])])} "
                 f"{sl}' lookup {one('/', end_sl)};")
    rule("", ha, "to_lc", g("!"))
    rule("", q, "to_s0")
    # "\\(" does not occur in code, so this line is the inside of a multi-line string
    rule("", bs, one("\\", interp), lp)
    rule("", gr, "to_bt")
    rule("", ha, one("#", o2), f"{ha} {q}")
    rule("", ha, one("#", o1), q)
    rule("", ha, one("#", ox), sl)
    first = cls(n for n in g.ascii if n not in (sp, sl, st, rp, g(","), g("="), g(".")))
    opener = cls(g(c) for c in "=(,:[!&|?{;")
    for back in (opener, f"{opener} {sp}", " ".join(g(c) for c in "return") + f" {sp}"):
        rule(back, sl, "to_x1", first)

    out += ["lookup scan {"] + rules + ["} scan;"]

    # ---- swap state twins for their final glyphs -------------------------------------
    def final(n, colour):
        return n if colour is None else f"{n}.{colour}"

    passes = []

    def flat(name, pairs):
        out.append(f"lookup {name} {{")
        src, dst = zip(*pairs)
        out.append(f"  sub {cls(src)} by {cls(dst)};" if len(src) > 1 else f"  sub {src[0]} by {dst[0]};")
        out.append(f"}} {name};")
        passes.append(name)

    passes.append("scan")
    for s in FULL_STATES:
        flat(f"end_{s}", [(f"{n}.{s}", final(n, FINAL[s])) for n in F])
    for s in ESCAPABLE:
        flat(f"end_{s}e", [(f"{n}.{s}e", f"{n}.escape") for n in g.ascii])
    flat("end_extra", [(n, final(b, c)) for n, (b, c) in g.extra.items()])

    # ---- words -----------------------------------------------------------------------
    ident = g.letters + g.digits
    lower = [n for n in g.letters if n not in g.upper]
    out.append(f"@ID = {cls(ident)};\n@L = {cls(g.letters)};\n@D = {cls(g.digits)};")
    out.append(f"@U = {cls(g.upper)};\n@LOW = {cls(lower)};")
    for c in ("keyword", "type", "number", "attribute", "directive", "function", "member"):
        single(f"as_{c}", [(n, f"{n}.{c}") for n in g.code])
        out.append(f"@ID_{c} = {cls(f'{n}.{c}' for n in ident)};")
    single("as_mark", [(f"{n}.comment", f"{n}.mark") for n in F])
    single("as_escape", [(f"{n}.string", f"{n}.escape") for n in g.ascii])

    def lookup(name, body):
        out.append(f"lookup {name} {{")
        out.extend("  " + b for b in body)
        out.append(f"}} {name};")
        passes.append(name)

    def spell(word, target=None, suffix=""):
        gs = [g(c) + suffix for c in word]
        return " ".join(f"{n}' lookup as_{target}" if target else f"{n}'" for n in gs)

    def plain(text):
        return " ".join(g(c) for c in text)

    # \u{1F600}
    hexa = cls(f"{g(c)}.string" for c in "0123456789abcdefABCDEF")
    lookup("unicode_escape", [
        f"sub {g('u')}.escape {g('{')}.string' lookup as_escape "
        + " ".join(f"{hexa}' lookup as_escape" for _ in range(n))
        + f" {g('}')}.string' lookup as_escape;" for n in range(8, 0, -1)])

    # // MARK: - Section
    allc = cls(f"{n}.comment" for n in F)
    lookup("mark", [f"sub {cls(f'{n}.mark' for n in F)} {allc}' lookup as_mark;"]
           + [f"sub {spell(w, 'mark', '.comment')};" for w in ("MARK:", "TODO:", "FIXME:")])

    # @attribute, #directive / #macro, $0 / $binding
    body = [f"sub [{g('@')}.attribute {g('$')}.attribute @ID_attribute] @ID' lookup as_attribute;",
            f"sub [{ha}.directive @ID_directive] @ID' lookup as_directive;",
            f"sub {g('@')}' lookup as_attribute @L;",
            f"sub {g('$')}' lookup as_attribute @ID;",
            f"sub {ha}' lookup as_directive @L;"]
    lookup("sigils", body)

    words = {}

    def word(w, *body):
        words.setdefault(w, []).extend(body)

    def sub(w, back="", ahead="", colour="keyword"):
        return f"sub {back} {spell(w, colour)} {ahead};"

    def ignore(w, back="", ahead=""):
        return f"ignore sub {back} {spell(w)} {ahead};"

    lp_, comma, colon = lp, g(","), g(":")
    list_start = (lp_, comma, f"{comma} {sp}")
    at = f"{g('@')}.attribute"            # already coloured by the time words are read
    binary = ("as", "in", "is", "where")
    colon_ok = set(kw.VALUES) | {"default"}

    for w in kw.RESERVED + kw.VALUES:
        if w in kw.LABEL_ONLY:
            word(w, *(ignore(w, b) for b in list_start))
        if w not in colon_ok:
            word(w, ignore(w, "", colon))
        word(w, sub(w))
    for w in kw.UNIQUE:
        not_name = [colon, g("."), f"{sp} {g('=')}"] + ([] if w in ("nonisolated", "didSet", "willSet") else [lp_])
        word(w, *(ignore(w, "", a) for a in not_name), sub(w))
    for w in kw.PLATFORMS:
        word(w, ignore(w, "", colon), sub(w))
    for w in kw.MODIFIER_ARG:
        word(w, sub(w, f"@ID_keyword {lp}", rp))
    for w in kw.OPAQUE:
        word(w, sub(w, "", f"{sp} [@U {lp} {g('~')} {at} {g('_')}]"))
    for w in kw.FIXITY:
        word(w, *(sub(w, "", f"{sp} {plain(n)}") for n in
                  ("func ", "operator ", "static ", "public ", "internal ", "private ", "fileprivate ", "package ")))
    for w in kw.MODIFIER + kw.SPECIFIER:
        if w in kw.MODIFIER:
            word(w, *(ignore(w, b) for b in list_start))
        word(w, *(ignore(w, "", f"{sp} {plain(b)} {sp}") for b in binary))
        word(w, sub(w, "", f"{sp} @L"))
        if w in kw.SPECIFIER:
            word(w, sub(w, "", f"{sp} [{lp} {g('[')} {g('.')} {at} {g('$')}.attribute]"),
                 sub(w, "", f"{sp} {g('&')} @L"))
        if w in ("package", "open", "unowned"):
            word(w, *(sub(w, "", plain(a)) for a in ("(set)", "(safe)", "(unsafe)")))
    for w in kw.ACCESSOR:
        word(w, *(sub(w, "", f"{sp} {plain(a)}") for a in ("{", "}", "async", "throws", "set", "get", "mutate")))
        if w == "set":
            word(w, sub(w, "", plain("(newValue)")))
    for w in kw.PRECEDENCE_KEY:
        if w == "assignment":
            word(w, *(sub(w, "", plain(a)) for a in (": true", ": false")))
        else:
            word(w, *(ignore(w, b) for b in list_start), sub(w, "", colon))
    for w in kw.PRECEDENCE_VALUE:
        word(w, sub(w, " ".join(f"{g(c)}.keyword" for c in "associativity") + f" {colon} {sp}"))
    for w in kw.AVAILABILITY_FLAG:
        word(w, sub(w, plain("*, ")), *(sub(w, plain(p) + f" {sp}") for p in ("S,",)))
    for w in kw.CONDITIONS:
        word(w, sub(w, "", lp, "directive"))
    word("of", sub("of", f"[@ID] {sp}", f"{sp} [@U {lp} {g('[')}]"))
    word("using", sub("using", "", f"{sp} {at}"), sub("using", "", f"{sp} {plain('nonisolated')}"))

    # Longest first, so that "in" never gets to look at "init".
    body = ["ignore sub @ID @ID';"]
    for w in kw.AFTER_DOT:
        body += [f"ignore sub {g('.')} {spell(w)} @ID;", sub(w, g("."))]
    body += [f"ignore sub {g('.')} @ID';"]
    for w in sorted(words, key=lambda w: (-len(w), w)):
        body += [ignore(w, "", "@ID")] + words[w]
    lookup("keywords", body)

    # Upper-case names are types.
    lookup("types", ["sub @ID_type @ID' lookup as_type;", "ignore sub @ID @ID';",
                     "sub @U' lookup as_type;",
                     f"sub {g('_')}' lookup as_type @U;"])

    # 1_000  0xFF  1.5  6.02e-23
    exp = cls(f"{g(c)}.number" for c in "eEpP")
    lookup("numbers", [
        f"sub [@ID_number {g('.')}.number {g('-')}.number {g('+')}.number] @ID' lookup as_number;",
        f"sub @ID_number {g('.')}' lookup as_number @D;",
        f"sub {exp} [{g('-')} {g('+')}]' lookup as_number @D;",
        "ignore sub @ID @D';", "sub @D' lookup as_number;"])

    # name( : walked right to left, so the parenthesis colours the whole name before it.
    out.append("lookup calls {")
    out.append(f"  rsub @ID' [{lp} @ID_function] by @ID_function;")
    out.append("} calls;")
    passes.append("calls")
    func = " ".join(f"{g(c)}.keyword" for c in "func")
    lookup("func_names", ["sub @ID_function @ID' lookup as_function;",
                          f"sub {func} {sp} @L' lookup as_function;"])
    lookup("members", ["sub @ID_member @ID' lookup as_member;",
                       f"ignore sub {g('.')} {g('.')} @L';",
                       f"sub {g('.')} @L' lookup as_member;"])

    out.append("feature calt {\n" + "\n".join(f"  lookup {p};" for p in passes) + "\n} calt;")
    return "\n".join(out) + "\n"

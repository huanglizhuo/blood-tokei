#!/usr/bin/env python3
"""Generate engine/langs.blood from data/languages.json (a copy of tokei's)."""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
LANGS = json.loads((ROOT / "data/languages.json").read_text(encoding="utf-8"))["languages"]
ESC = {"\\": "\\", '"': '"', "'": "'", "n": "\n", "t": "\t", "r": "\r"}


def unescape(s):
    """tokei's build.rs pastes these strings into Rust string literals."""
    out, i = "", 0
    while i < len(s):
        if s[i] == "\\":
            out += ESC[s[i + 1]]
            i += 2
        else:
            out += s[i]
            i += 1
    return out


def lit(s):
    for a, b in (("\\", "\\\\"), ('"', '\\"'), ("\n", "\\n"), ("\t", "\\t"), ("\r", "\\r"), ("$", "$$")):
        s = s.replace(a, b)
    return f'"{s}"'


def nibbles(groups):
    """Tables (lo0, hi0, lo1, hi1), one bit per bucket of tokens: a token can start at `b, c` only if
    lo0[b & 15] & hi0[b >> 4] & lo1[c & 15] & hi1[c >> 4] != 0. A one-byte token accepts any `c`.
    Buckets never mix groups. Also returns the bits of each group and whether none of its buckets were merged."""
    every = frozenset(range(16))
    one = lambda b: (frozenset([b & 15]), frozenset([b >> 4]))
    buckets = []
    for g, strings in enumerate(groups):
        buckets += sorted({(g,) + one(b[0]) + (one(b[1]) if len(b) > 1 else (every, every)) for b in (s.encode() for s in strings)},
                          key=lambda t: [sorted(x) for x in t[1:]])
    size = lambda t: len(t[1]) * len(t[2]) * len(t[3]) * len(t[4])
    join = lambda t, u: (t[0],) + tuple(x | y for x, y in zip(t[1:], u[1:]))
    merged = set()
    while len(buckets) > 8:
        i, j = min(((i, j) for j in range(len(buckets)) for i in range(j) if buckets[i][0] == buckets[j][0]),
                   key=lambda p: size(join(buckets[p[0]], buckets[p[1]])) - size(buckets[p[0]]) - size(buckets[p[1]]))
        merged.add(buckets[i][0])
        buckets[i] = join(buckets[i], buckets.pop(j))
    tables = [[sum(1 << k for k, t in enumerate(buckets) if n in t[part]) for n in range(16)] for part in range(1, 5)]
    return tables, [sum(1 << k for k, t in enumerate(buckets) if t[0] == g) for g in range(len(groups))], merged


def arr(xs):
    return "[" + ", ".join(f"{x}u8" for x in xs) + "]"


FAMILY = {"Markdown": 1, "UnrealDeveloperMarkdown": 1, "Rust": 2, "LinguaFranca": 3,
          **{k: 4 for k in ("Html", "RubyHtml", "Svelte", "Vue", "GlimmerJs", "GlimmerTs")}, "Jupyter": 5}

keys = sorted(LANGS, key=lambda k: k.encode())
strs, rows = [], []
filenames, suffixes, exts, shebangs, envs, mimes = [], [], {}, [], [], []
for i, k in enumerate(keys):
    v = LANGS[k]
    assert "contexts" not in v
    get = lambda p: [unescape(x) for x in v.get(p, [])]
    pairs = lambda p: [(unescape(a), unescape(b)) for a, b in v.get(p, [])]
    longest_first = lambda ps: sorted(ps, key=lambda p: -max(len(p[0].encode()), len(p[1].encode())))
    line, multi, nested = get("line_comment"), pairs("multi_line_comments"), pairs("nested_comments")
    verbatim, quote, doc = longest_first(pairs("verbatim_quotes")), longest_first(pairs("quotes")), pairs("doc_quotes")
    imp = list(dict.fromkeys([p[0] for p in quote + doc + multi + nested] + get("important_syntax")))
    ext = get("extensions")
    offs = []
    for part in (line, multi, nested, verbatim, quote, doc, imp, ext):
        offs.append(len(strs))
        for x in part:
            strs.extend(x if isinstance(x, tuple) else [x])
    offs.append(len(strs))
    family = FAMILY.get(k, 0)
    stops = [s for p in verbatim + quote + doc + multi + nested for s in p] + line + imp + ["\\"] + (["\n"] if family == 2 else [])
    # Tokens grouped by what they mean on a line that starts outside strings and comments.
    both = [x for x in line if x in imp]
    tables, bits, merged = nibbles([[x for x in line if x not in imp], both, [x for x in imp if x not in line], [x for x in stops if x not in line + imp]])
    odd = any(c.isspace() or c == "\\" for x in line for c in x)
    bulk = not (odd or v.get("literate", False) or k.startswith("Fortran") or k == "Jupyter")
    opens = [a for a, _ in verbatim + quote + doc]


    def seen(a):
        """Does `skim` notice the verbatim string opened by `a`, by an important token in it?"""
        o, x = min(((a.find(x), x) for x in imp if x in a), default=(0, None))
        return x is not None and (o == 0 or len(x) > 1 or any(a[o - 1:].startswith(b) for b, _ in verbatim))


    solid = family in (0, 2) and all(seen(a) for a, _ in verbatim) and not any(a[0] == x[0] for a in opens for x in line)
    exact = not merged & {0, 1} and all(len(x.encode()) <= 2 for x in line)
    rows.append(
        f"    Lang {{ key: {lit(k)}, name: {lit(v.get('name', k))}, family: {family}u8, "
        f"literate: {str(v.get('literate', False)).lower()}, nests: {str(v.get('nested', False)).lower()}, "
        + ", ".join(f"{n}: {o}u16" for n, o in zip(("line", "multi", "nested", "verbatim", "quote", "doc", "imp", "ext", "end"), offs))
        + f", bulk: {str(bulk).lower()}, solid: {str(solid).lower()}, exact: {str(exact).lower()}, line_bits: {bits[0] | bits[1]}u8, imp_bits: {bits[1] | bits[2]}u8"
        + ", lo0: {}, hi0: {}, lo1: {}, hi1: {} }},".format(*map(arr, tables)))
    filenames += [(x, i) for x in get("filenames")]
    suffixes += [(x, i) for x in get("path_suffixes")]
    for x in ext:
        exts.setdefault(x, i)
    shebangs += [(x, i) for x in get("shebangs")]
    envs += [(x, i) for x in get("env")]
    mimes += [(x, i) for x in get("mime")]

names = {}
for i, k in enumerate(keys):
    names.setdefault(LANGS[k].get("name", k).lower(), i)

out = ["// @generated by scripts/gen_langs.py from data/languages.json. Do not edit.", "namespace engine", ""]


def table(name, ty, items):
    out.append(f"priv const {name}: [{ty}; {len(items)}] = [")
    out.extend(items)
    out.append("]\n")


out.append("""/// One row of the table. The `u16` fields are offsets into `STRS`; each list ends where the next starts
/// (`end` closes `ext`). `multi`, `nested`, `verbatim`, `quote` and `doc` hold start/end pairs.
/// `lo0[b & 15] & hi0[b >> 4] & lo1[c & 15] & hi1[c >> 4]` is nonzero wherever a token starts with `b, c`;
/// it has one of `line_bits` where that may be a line comment, one of `imp_bits` for an important token.
/// `bulk`: `skim` may count the plain lines. `solid`: it may also pass over strings and what a line comment hides.
/// `exact`: two bytes tell a line comment for certain.
struct Lang {
    key: str, name: str, family: u8, literate: bool, nests: bool,
    line: u16, multi: u16, nested: u16, verbatim: u16, quote: u16, doc: u16, imp: u16, ext: u16, end: u16,
    bulk: bool, solid: bool, exact: bool, line_bits: u8, imp_bits: u8,
    lo0: [u8; 16], hi0: [u8; 16], lo1: [u8; 16], hi1: [u8; 16],
}

/// The first eight bytes of `STRS[i]`, little-endian; `cut` shifts out the bytes a shorter one lacks.
@derive(Copy)
struct Tok { word: u64, cut: u64 }
""")
table("LANGS", "Lang", rows)
table("STRS", "str", [f"    {lit(s)}," for s in strs])
table("TOKS", "Tok", [f"    Tok {{ word: {int.from_bytes(s.encode()[:8], 'little')}u64, cut: {64 - 8 * min(8, len(s.encode()))}u64 }}," for s in strs])
table("LOWER_NAMES", "Named", [f"    Named {{ s: {lit(n)}, id: {i}u16 }}," for n, i in sorted(names.items(), key=lambda p: p[0].encode())])
table("EXTENSIONS", "Named", [f"    Named {{ s: {lit(n)}, id: {i}u16 }}," for n, i in sorted(exts.items(), key=lambda p: p[0].encode())])
for name, items in (("FILENAMES", filenames), ("SUFFIXES", suffixes), ("SHEBANGS", shebangs), ("ENVS", envs), ("MIMES", mimes)):
    table(name, "Named", [f"    Named {{ s: {lit(s)}, id: {i}u16 }}," for s, i in items])
for k in ("C", "Css", "Html", "JavaScript", "LinguaFranca", "Markdown", "Python"):
    out.append(f"priv const ID_{k.upper()}: u16 = {keys.index(k)}u16")
(ROOT / "engine/langs.blood").write_text("\n".join(out) + "\n", encoding="utf-8")
print(len(keys), "languages,", len(strs), "strings")

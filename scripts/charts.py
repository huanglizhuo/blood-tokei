#!/usr/bin/env python3
"""Draw docs/*.svg from the tables in README.md. Run it after changing a number there."""
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text()
THEMES = {
    "light": {"text": "#1f2328", "dim": "#59636e", "bars": ["#afb8c1", "#cf222e", "#f0a0a4"]},
    "dark": {"text": "#f0f6fc", "dim": "#9198a1", "bars": ["#656c76", "#f85149", "#8f3a3a"]},
}
WIDTH, FULL, BAR = 800, 600, 18


def table(heading):
    """The cells of the first table under `heading`, without its header."""
    body = README.split(f"\n### {heading}\n", 1)[1].split("\n### ")[0].split("\n## ")[0]
    lines = [l for l in body.splitlines() if l.startswith("|")][2:]
    return [[c.strip().replace("**", "") for c in l.strip("|").split("|")] for l in lines]


def num(cell):
    return float(re.match(r"[\d,.]+", cell)[0].replace(",", ""))


def draw(name, note, series, rows, scale=None):
    """`rows`: (label, [(value, text)]). Bars are relative to the first of their row, or to `scale`."""
    step = 26 + len(series) * (BAR + 3) + 12
    height = 62 + step * len(rows)
    for theme, c in THEMES.items():
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" '
               'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="14">']

        def text(x, y, s, fill, extra=""):
            out.append(f'<text x="{x:g}" y="{y:g}" fill="{fill}"{extra}>{escape(s)}</text>')

        x = 0
        for s, colour in zip(series, c["bars"]):
            out.append(f'<rect x="{x}" y="4" width="12" height="12" rx="2" fill="{colour}"/>')
            text(x + 18, 15, s, c["text"])
            x += 44 + 8 * len(s)
        text(0, 38, note, c["dim"], ' font-size="12"')
        y = 62
        for label, bars in rows:
            text(0, y + 12, label, c["text"], ' font-weight="600"')
            y += 20
            for i, (value, s) in enumerate(bars):
                w = max(2, FULL * value / (scale or bars[0][0]))
                out.append(f'<rect x="0" y="{y}" width="{w:.1f}" height="{BAR}" rx="2" fill="{c["bars"][i]}"/>')
                text(w + 8, y + 14, s, c["text"] if i else c["dim"], ' font-weight="600"' if i == 1 else "")
                y += BAR + 3
            y += step - 20 - len(series) * (BAR + 3)
        out.append("</svg>\n")
        (ROOT / "docs" / f"{name}-{theme}.svg").write_text("\n".join(out))


TIME = "Time relative to Rust tokei on the same tree; shorter is better"
draw("speed-linux", TIME, ["Rust tokei", "blood-tokei"],
     [(f"{t} · {m}", [(num(a), a), (num(b), f"{b} · {x} speedup")]) for m, t, a, b, x in table("Speed on Linux x86_64")])
draw("speed-macos", TIME, ["Rust tokei", "blood-tokei", "blood-tokei, repeat run with --cache"],
     [(t, [(num(a), a), (num(b), f"{b} · {x} speedup"), (num(r), re.sub(r" \((.*)\)", r" · \1 speedup", r))])
      for t, a, b, x, r in table("Speed on macOS")])
size = table("Binary size")
mb = lambda s: f"{num(s) / 1e6:.2f} MB"
draw("size", "Size of the binary; shorter is better", ["Rust tokei", "blood-tokei"],
     [(t, [(num(a), mb(a)), (num(b), f"{mb(b)} · {x}")]) for t, a, b, x in size], max(num(r[1]) for r in size))


def race(machine, tree, rust, bokei, speedup):
    """docs/race.svg: both bars fill in the measured time, then the loop rests. Without motion it shows the end."""
    start, rest, track = 0.6, 2.5, 640
    cycle = start + num(rust) / 1000 + rest
    pc = lambda s: f"{100 * s / cycle:.3f}%"
    css, lanes = [], []
    for i, (name, ms, colour) in enumerate([("Rust tokei", num(rust), "#7d8590"), ("blood-tokei", num(bokei), "#f85149")]):
        end, y = start + ms / 1000, 96 + 62 * i
        css.append(f"@keyframes run{i} {{ 0%, {pc(start)} {{ transform: translateX(-{track}px) }} {pc(end)}, 100% {{ transform: none }} }}\n"
                   f"@keyframes show{i} {{ 0%, {pc(end)} {{ opacity: 0 }} {pc(end + 0.12)}, 100% {{ opacity: 1 }} }}\n"
                   f".run{i} {{ animation: run{i} {cycle:.3f}s linear infinite }} .show{i} {{ animation: show{i} {cycle:.3f}s linear infinite }}")
        lanes.append(f'<text x="32" y="{y}" fill="#f0f6fc" font-size="16" font-weight="600">{name}</text>\n'
                     + (f'<text class="show{i}" x="{32 + track}" y="{y}" fill="{colour}" font-size="16" font-weight="700" text-anchor="end">{speedup} speedup</text>\n' if i else "")
                     + f'<clipPath id="lane{i}"><rect x="32" y="{y + 10}" width="{track}" height="20" rx="4"/></clipPath>\n'
                     f'<g clip-path="url(#lane{i})"><rect x="32" y="{y + 10}" width="{track}" height="20" fill="#21262d"/>'
                     f'<rect class="run{i}" x="32" y="{y + 10}" width="{track}" height="20" rx="4" fill="{colour}"/></g>\n'
                     f'<text class="show{i}" x="{44 + track}" y="{y + 26}" fill="#f0f6fc" font-size="18" font-weight="700">{ms / 1000:.2f} s</text>')
    (ROOT / "docs" / "race.svg").write_text("\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} 212" '
        'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">',
        "<style>@media (prefers-reduced-motion: no-preference) {", *css, "}</style>",
        f'<rect width="{WIDTH}" height="212" rx="12" fill="#0d1117"/>',
        f'<text x="32" y="40" fill="#f0f6fc" font-size="18" font-weight="700">Counting {escape(tree)}</text>',
        f'<text x="32" y="61" fill="#9198a1" font-size="13">Played in real time · {escape(machine)}, Linux x86_64</text>',
        *lanes, "</svg>\n"]))


race(*table("Speed on Linux x86_64")[0])

#!/usr/bin/env python3
"""Compare our tokei with the reference one, flag set by flag set.

compare.py --ref REF [--bin BIN] [--quick] DIR...

Runs both binaries with cwd = DIR on every case and compares exit code, stderr and stdout.
JSON/YAML/CBOR report order is random in tokei, so reports are sorted before comparing.
Exits 1 and prints the first differences when any case differs.
"""
import argparse, difflib, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

QUICK = [["-o", "json", "."], ["."]]
FULL = QUICK + [
    ["-f", "."], ["-C", "."], ["-f", "-C", "."], ["-f", "-c", "120", "."], ["-n", "commas", "."],
    ["-n", "dots", "-s", "code", "."], ["-n", "underscores", "-s", "lines", "."],
    ["-s", "files", "."], ["-r", "blanks", "."], ["-s", "comments", "."],
    ["--hidden", "-o", "json", "."], ["--no-ignore", "-o", "json", "."],
    ["--no-ignore-vcs", "-o", "json", "."], ["--no-ignore-dot", "-o", "json", "."],
    ["--no-ignore-parent", "-o", "json", "."], ["-e", "*.rs", "-e", "sub", "-o", "json", "."],
    ["-t", "Rust,C,Markdown", "-o", "json", "."], ["-o", "yaml", "."], ["-o", "cbor", "."],
    ["--streaming", "json", "."], ["--streaming", "simple", "."],
]


def sort_reports(v):
    if isinstance(v, dict):
        return {k: sorted((sort_reports(r) for r in x), key=lambda r: json.dumps(r, sort_keys=True))
                if isinstance(x, list) else sort_reports(x) for k, x in v.items()}
    return v


def cbor(b, i=0):
    """Minimal decoder for what serde_cbor emits; returns (value, next index)."""
    major, info = b[i] >> 5, b[i] & 31
    i += 1
    if info < 24: n = info
    elif info < 28:
        w = 1 << (info - 24); n = int.from_bytes(b[i:i + w], "big"); i += w
    else: n = None
    if major == 0: return n, i
    if major == 3: return b[i:i + n].decode("utf-8", "replace"), i + n
    if major == 4:
        out = []
        for _ in range(n): v, i = cbor(b, i); out.append(v)
        return out, i
    if major == 5:
        out = {}
        while n is None and b[i] != 0xFF or n:
            k, i = cbor(b, i); v, i = cbor(b, i); out[k] = v
            if n: n -= 1
        return out, i + (n is None)
    if major == 7: return {20: False, 21: True, 22: None}[info], i
    raise ValueError(f"cbor major {major}")


def normalise(args, out):
    fmt = args[args.index("-o") + 1] if "-o" in args else None
    if fmt == "json":
        # key order matters, report order does not
        return json.dumps(sort_reports(json.loads(out)), indent=1).splitlines() if out else []
    if fmt == "cbor":
        v, end = cbor(bytes.fromhex(out.decode().strip()))
        return [f"{end} bytes"] + json.dumps(sort_reports(v), indent=1).splitlines()
    lines = out.decode("utf-8", "replace").split("\n")
    # ponytail: yaml, streaming and equal sort keys compare as line multisets
    return sorted(lines) if fmt == "yaml" or "--streaming" in args or "-s" in args or "-r" in args else lines


def run(binary, args, cwd):
    p = subprocess.run([binary, *args], cwd=cwd, capture_output=True, env={**os.environ, "NO_COLOR": "1"})
    return p.returncode, p.stdout, p.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--bin", default="./tokei")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("dirs", nargs="+")
    a = ap.parse_args()
    ref, ours, bad = os.path.abspath(a.ref), os.path.abspath(a.bin), 0
    for d in a.dirs:
        for args in QUICK if a.quick else FULL:
            with ThreadPoolExecutor(2) as ex:
                (rc1, o1, e1), (rc2, o2, e2) = ex.map(lambda b: run(b, args, d), [ref, ours])
            label = f"{d}: {' '.join(args)}"
            try:
                want, got = normalise(args, o1), normalise(args, o2)
            except Exception as err:
                print(f"DIFF {label}: cannot parse output: {err}"); bad += 1; continue
            if (rc1, want, e1) == (rc2, got, e2):
                print(f"ok   {label}")
                continue
            bad += 1
            print(f"DIFF {label}: rc {rc1} vs {rc2}")
            diff = list(difflib.unified_diff(want, got, "ref", "ours", n=4, lineterm="")) if max(len(want), len(got)) < 20000 \
                else [f"- {x}\n+ {y}" for x, y in zip(want, got) if x != y]
            print("\n".join(diff[:30]))
            if e1 != e2: print("stderr ref :", e1[:300]); print("stderr ours:", e2[:300])
    print(f"{bad} differing case(s)")
    sys.exit(bad > 0)


main()

# bokei

**bokei is a rewrite of [tokei](https://github.com/XAMPPRocky/tokei) in the
[Blood](https://github.com/anomalyco/blood) programming language.** It counts code, comments and
blank lines per language, follows tokei 15.0.0's options and output, and builds a program called
`tokei`. It is an independent project, not affiliated with tokei's authors, and is available under
the same licence: MIT or Apache-2.0.

## Compared with Rust tokei

In short: 5 to 10 times as fast on the Linux servers tested, 1.1 to 1.6 times on macOS source trees
(5 to 6 times on a few very large files), and a binary about a third of the size.

### Speed on Linux x86_64

Median wall time, files already in the page cache.

| Machine | Tree | Rust tokei | bokei | Speedup |
|---|---|---:|---:|---:|
| 1 vCPU Skylake VM | Rust crates, 11,893 files | 3866 ms | 382 ms | **9.9x** |
| 1 vCPU Skylake VM | Flutter, 13,399 files | 1942 ms | 241 ms | **8.0x** |
| 5 vCPU Xeon E5-2690 v2 VM | Rust crates, 11,893 files | 1413 ms | 260 ms | **5.2x** |
| 5 vCPU Xeon E5-2690 v2 VM | Flutter, 13,399 files | 800 ms | 157 ms | **5.1x** |

The Skylake numbers are from the AVX2 build. The `x86-64-v2` build took 430 ms and 264 ms there.

### Speed on macOS

Apple M5 Pro, 15 cores, median wall time, files already in the page cache. The last column is a
repeat run with [`--cache`](#--cache-file), which Rust tokei does not have.

| Tree | Rust tokei | bokei | Speedup | bokei, repeat run with `--cache` |
|---|---:|---:|---:|---:|
| Rust crates, 53,288 files | 1263 ms | 792 ms | **1.6x** | 137 ms (9.4x) |
| Node packages, 55,746 files | 1007 ms | 865 ms | **1.2x** | 125 ms (8.3x) |
| Platform SDKs, 36,399 files | 1571 ms | 1219 ms | **1.3x** | 572 ms (2.7x) |
| Flutter, 13,399 files | 315 ms | 250 ms | **1.3x** | 64 ms (4.8x) |
| 12 large files, 2.7 million lines | 103 ms | 21 ms | **4.9x** | 6 ms (18.7x) |

On macOS, opening and closing that many small files takes most of the time, whatever does the
counting, so a full scan cannot gain much more there.

Speedups are the median of the per-round ratios, with the programs run in turn, so they can differ
slightly from the ratio of the two medians. The macOS machine was busy with other work, and results
moved between runs. Over three runs the speedup without `--cache` was 1.3x to 1.6x for the crates,
1.1x to 1.2x for the Node packages, 1.2x to 1.4x for the SDKs, 1.3x to 1.6x for Flutter, and 4.9x to
6.1x for the large files.

### Binary size

| Build | Rust tokei | bokei | Ratio |
|---|---:|---:|---:|
| macOS arm64, as built | 4,240,064 B | 1,244,962 B | **3.4x smaller** |
| macOS arm64, both stripped | 3,259,560 B | 1,244,978 B | **2.6x smaller** |
| Linux x86_64, as built | 5,534,232 B | 1,396,808 B | **4.0x smaller** |
| Linux x86_64, both stripped | 4,254,192 B | 1,396,592 B | **3.0x smaller** |

Rust tokei is 15.0.0 with its default features and release profile, which gives JSON output only.
bokei always includes JSON, YAML and CBOR; Rust tokei with all of them is 3,826,000 B stripped on macOS.

## Build

Built with Blood 0.0.23, tested on macOS arm64 and Linux x86_64.

```bash
blood build tokei.main -o tokei --lto full
```

For Linux x86_64, add `--target x86_64-unknown-linux-gnu`. Blood's default there needs a CPU with
AVX2; set `BLOOD_CPU=x86-64-v2` for a binary that also runs on older ones. The Linux binaries tested
were cross-built on macOS.

`--opt s --lto full` gives a binary about 25% smaller (931,432 B on macOS); on a 53,000-file tree it ran at about the same speed.

## `--cache <file>`

The only option tokei does not have; it is left out of `--help`. It keeps per-file counts in
`<file>` and skips opening files whose inode, device, size, mtime and ctime are unchanged.

- Only has an effect on macOS. On Linux it is accepted, but no cache is written.
- Off unless given. The output is the same with and without it.
- Files changed within 2 seconds of the start of a run are counted but not stored.
- A damaged or outdated cache is ignored and rebuilt. An existing file that is not a tokei cache
  is never overwritten. If the cache cannot be written, tokei warns and still prints the result.

## Checks

```bash
blood test
python3 scripts/compare.py --ref /path/to/rust/tokei --bin ./tokei DIR...
```

The reference tokei needs `--features all` for the YAML and CBOR cases.

## Known differences from tokei

- Some Lingua Franca inputs crash tokei, and so does `--files` on some trees ("capacity overflow");
  this version finishes both.
- Embedded languages are followed 32 levels deep, and JSON input 128 levels deep.
- `-v` does not reproduce tokei's debug logs, and error lines carry no timestamp.
- Usage errors are never coloured.
- `--streaming` rows are printed after counting, not during it.
- Jupyter notebooks whose objects are written as arrays are not accepted.
- YAML output quotes file names containing a newline or U+2028 differently.
- Ignore rules in non-UTF-8 parent ignore files are not applied the same way.

## Licence

Like tokei, bokei is available under either the [MIT](LICENCE-MIT) or the
[Apache 2.0](LICENCE-APACHE) licence, at your option. tokei is copyright Erin Power;
`data/languages.json` is copied from it. `vendor/walk` is a modified copy of Blood's `walk`
package, under its own [MIT licence](vendor/walk/LICENSE).

# blood-tokei

**blood-tokei is a rewrite of [tokei](https://github.com/XAMPPRocky/tokei) in the
[Blood](https://github.com/anomalyco/blood) programming language.** It counts code, comments and
blank lines per language, follows tokei 15.0.0's options and output, and adds
[28 languages](#languages-tokei-1500-does-not-have). The program is called `bokei`. It is an
independent project, not affiliated with tokei's authors, and is available under the same licence:
MIT or Apache-2.0.

<img src="docs/race.svg" width="100%" alt="Animation in real time: on a 1 vCPU Linux VM, blood-tokei counts 11,893 files in 0.38 seconds and Rust tokei in 3.87 seconds">

## Compared with Rust tokei

In short: 5 to 10 times as fast on the Linux servers tested, 1.1 to 1.6 times on macOS source trees
(5 to 6 times on a few very large files), and a binary about a third of the size.

### Speed on Linux x86_64

Median wall time, files already in the page cache.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/speed-linux-dark.svg">
  <img src="docs/speed-linux-light.svg" width="100%" alt="Bar chart: on Linux, blood-tokei takes about a tenth to a fifth of Rust tokei's time">
</picture>

<details>
<summary>Exact numbers</summary>

| Machine | Tree | Rust tokei | blood-tokei | Speedup |
|---|---|---:|---:|---:|
| 1 vCPU Skylake VM | Rust crates, 11,893 files | 3866 ms | 382 ms | **9.9x** |
| 1 vCPU Skylake VM | Flutter, 13,399 files | 1942 ms | 241 ms | **8.0x** |
| 5 vCPU Xeon E5-2690 v2 VM | Rust crates, 11,893 files | 1413 ms | 260 ms | **5.2x** |
| 5 vCPU Xeon E5-2690 v2 VM | Flutter, 13,399 files | 800 ms | 157 ms | **5.1x** |

</details>

The Skylake numbers are from the AVX2 build. The `x86-64-v2` build took 430 ms and 264 ms there.

### Speed on macOS

Apple M5 Pro, 15 cores, median wall time, files already in the page cache. The third bar is a
repeat run with [`--cache`](#--cache-file), which Rust tokei does not have.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/speed-macos-dark.svg">
  <img src="docs/speed-macos-light.svg" width="100%" alt="Bar chart: on macOS, blood-tokei is 1.2 to 1.6 times as fast on source trees and 4.9 times on large files">
</picture>

<details>
<summary>Exact numbers</summary>

| Tree | Rust tokei | blood-tokei | Speedup | blood-tokei, repeat run with `--cache` |
|---|---:|---:|---:|---:|
| Rust crates, 53,288 files | 1263 ms | 792 ms | **1.6x** | 137 ms (9.4x) |
| Node packages, 55,746 files | 1007 ms | 865 ms | **1.2x** | 125 ms (8.3x) |
| Platform SDKs, 36,399 files | 1571 ms | 1219 ms | **1.3x** | 572 ms (2.7x) |
| Flutter, 13,399 files | 315 ms | 250 ms | **1.3x** | 64 ms (4.8x) |
| 12 large files, 2.7 million lines | 103 ms | 21 ms | **4.9x** | 6 ms (18.7x) |

</details>

On macOS, opening and closing that many small files takes most of the time, whatever does the
counting, so a full scan cannot gain much more there.

Speedups are the median of the per-round ratios, with the programs run in turn, so they can differ
slightly from the ratio of the two medians. The macOS machine was busy with other work, and results
moved between runs. These times were measured with tokei 15.0.0's own language table; the languages
added since did not change blood-tokei's speed measurably. Over three runs the speedup without
`--cache` was 1.3x to 1.6x for the crates, 1.1x to 1.2x for the Node packages, 1.2x to 1.4x for the
SDKs, 1.3x to 1.6x for Flutter, and 4.9x to 6.1x for the large files.

### Binary size

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/size-dark.svg">
  <img src="docs/size-light.svg" width="100%" alt="Bar chart: the blood-tokei binary is 2.6 to 3.9 times smaller than Rust tokei's">
</picture>

<details>
<summary>Exact numbers</summary>

| Build | Rust tokei | blood-tokei | Ratio |
|---|---:|---:|---:|
| macOS arm64, as built | 4,240,064 B | 1,244,962 B | **3.4x smaller** |
| macOS arm64, both stripped | 3,259,560 B | 1,244,978 B | **2.6x smaller** |
| Linux x86_64, as built | 5,534,232 B | 1,427,072 B | **3.9x smaller** |
| Linux x86_64, both stripped | 4,254,192 B | 1,426,856 B | **3.0x smaller** |

</details>

Rust tokei is 15.0.0 with its default features and release profile, which gives JSON output only.
blood-tokei always includes JSON, YAML and CBOR; Rust tokei with all of them is 3,826,000 B stripped
on macOS.

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/huanglizhuo/blood-tokei/main/install.sh | sh
```

This checks the download's SHA-256 and puts `bokei` in `~/.local/bin`; set `BOKEI_INSTALL_DIR` for
another directory. Or download an archive from the
[releases page](https://github.com/huanglizhuo/blood-tokei/releases):

| System | Archive | Needs |
|---|---|---|
| macOS, Apple silicon | `bokei-macos-arm64.tar.gz` | macOS 15 |
| Linux x86_64 | `bokei-linux-x86_64.tar.gz` | glibc 2.34 |
| Linux arm64 | `bokei-linux-arm64.tar.gz` | glibc 2.34 |

The Linux x86_64 release is the `x86-64-v2` build, 1,491,760 B, which does not need AVX2. For the
slightly faster AVX2 build, build it yourself.

The macOS binary is not notarized, so macOS blocks it if the archive was downloaded with a browser.
The install script is not affected.

## Build

Built with Blood 0.0.23, tested on macOS arm64, Linux x86_64 and Linux arm64.

```bash
blood build bokei.main -o bokei --lto full
```

For Linux x86_64, add `--target x86_64-unknown-linux-gnu`; when building on another system, point
`BLOOD_CC` at a compiler that can link for Linux. Blood's default there needs a CPU with
AVX2; set `BLOOD_CPU=x86-64-v2` for a binary that also runs on older ones. The Linux binaries timed
above were cross-built on macOS.

`--opt s --lto full` gives a binary about 25% smaller (931,425 B on macOS); on a 53,000-file tree it
ran at about the same speed.

## `--cache <file>`

Not a tokei option, and left out of `--help`. It keeps per-file counts in
`<file>` and skips opening files whose inode, device, size, mtime and ctime are unchanged.

- Only has an effect on macOS. On Linux it is accepted, but no cache is written.
- Off unless given. The output is the same with and without it.
- Files changed within 2 seconds of the start of a run are counted but not stored.
- A damaged or outdated cache is ignored and rebuilt. An existing file that is not a bokei cache
  is never overwritten. If the cache cannot be written, bokei warns and still prints the result.

## `--pack <index>`

Counts files whose contents are stored back to back in a few large data files, so that a program
that already holds them need not write one file each. tokei does not have this option.

The index is a list of entries, one per file, each of four NUL-terminated fields: data file path,
offset (decimal), length (decimal), file name. Nothing separates the entries.

```bash
printf 'data.bin\00\06\0./a.rs\0' > index
bokei --pack index --output json
```

- Exactly the listed files are counted. No directory is walked, and no ignore file, configuration
  file or hidden-file rule is read.
- Language detection, shebangs, counting, sorting and output are as for a file of that name on
  disk, and the output calls the file by that name. `-t` and the output options work as usual.
- Paths, `-e`, `--hidden`, the `--no-ignore` options, `--languages` and `--cache` cannot be used
  with it.
- Any fault in the index (a missing field, a number that is not decimal or is too large, a range
  past the end of a data file, a data file that cannot be opened) ends the run with a message and
  a non-zero status.
- Data files are memory-mapped and must not change while bokei runs.

## Languages tokei 15.0.0 does not have

They come from open tokei pull requests; the numbers link to them.

| Language | Files | From |
|---|---|---|
| Aiken | `.ak` | [1410](https://github.com/XAMPPRocky/tokei/pull/1410) |
| AL | `.al` | [1370](https://github.com/XAMPPRocky/tokei/pull/1370) |
| Asymptote | `.asy` | [1349](https://github.com/XAMPPRocky/tokei/pull/1349) |
| Blood | `.blood` | [1416](https://github.com/XAMPPRocky/tokei/pull/1416) |
| Bruno | `.bru` | [1284](https://github.com/XAMPPRocky/tokei/pull/1284) |
| CUDA Header | `.cuh` | [1251](https://github.com/XAMPPRocky/tokei/pull/1251) |
| Diff | `.diff`, `.patch` | [1332](https://github.com/XAMPPRocky/tokei/pull/1332) |
| Expect | `.exp` | [1084](https://github.com/XAMPPRocky/tokei/pull/1084) |
| Generic config | `.conf` | [1002](https://github.com/XAMPPRocky/tokei/pull/1002) |
| Hare | `.ha` | [1302](https://github.com/XAMPPRocky/tokei/pull/1302) |
| HIP | `.hip` | [1387](https://github.com/XAMPPRocky/tokei/pull/1387) |
| Kaitai Struct YAML | `.ksy` | [1257](https://github.com/XAMPPRocky/tokei/pull/1257) |
| KDL | `.kdl` | [1267](https://github.com/XAMPPRocky/tokei/pull/1267) |
| Luau | `.luau` | [1335](https://github.com/XAMPPRocky/tokei/pull/1335) |
| Mcfunction | `.mcfunction` | [1241](https://github.com/XAMPPRocky/tokei/pull/1241) |
| Nickel | `.ncl` | [1244](https://github.com/XAMPPRocky/tokei/pull/1244) |
| Noir | `.nr` | [1243](https://github.com/XAMPPRocky/tokei/pull/1243) |
| Pkl | `.pkl`, `PklProject` | [1256](https://github.com/XAMPPRocky/tokei/pull/1256) |
| Prisma | `.prisma` | [1211](https://github.com/XAMPPRocky/tokei/pull/1211) |
| Robot Framework | `.robot`, `.resource` | [1288](https://github.com/XAMPPRocky/tokei/pull/1288) |
| SaltStack | `.sls` | [1325](https://github.com/XAMPPRocky/tokei/pull/1325) |
| SELinux Policy Source File | `.te` | [1187](https://github.com/XAMPPRocky/tokei/pull/1187) |
| Starlark | `.star`, `.fizz` | [1338](https://github.com/XAMPPRocky/tokei/pull/1338) |
| Teal | `.tl` | [1378](https://github.com/XAMPPRocky/tokei/pull/1378) |
| Veryl | `.veryl` | [1287](https://github.com/XAMPPRocky/tokei/pull/1287) |
| Visual Studio Solution (slnx) | `.slnx` | [1254](https://github.com/XAMPPRocky/tokei/pull/1254) |
| Vyper | `.vy` | [1354](https://github.com/XAMPPRocky/tokei/pull/1354) |
| WESL | `.wesl` | [1250](https://github.com/XAMPPRocky/tokei/pull/1250) |

These languages gained files:

| Language | Added files | From |
|---|---|---|
| Assembly | `.nasm` | [1345](https://github.com/XAMPPRocky/tokei/pull/1345) |
| Autoconf | `configure.ac` | [1183](https://github.com/XAMPPRocky/tokei/pull/1183) |
| Dockerfile | `Containerfile`, `.containerfile`, `.containerignore` | [1274](https://github.com/XAMPPRocky/tokei/pull/1274) |
| HCL | `.tofu` | [1261](https://github.com/XAMPPRocky/tokei/pull/1261) |
| Nextflow | `nextflow.config` | [1344](https://github.com/XAMPPRocky/tokei/pull/1344) |
| Perl | `.t` | [1355](https://github.com/XAMPPRocky/tokei/pull/1355) |
| Scheme | `.sld` | [1262](https://github.com/XAMPPRocky/tokei/pull/1262) |
| Stata | `.ado` | [1260](https://github.com/XAMPPRocky/tokei/pull/1260) |
| TeX | `.dtx`, `.ins` | [1239](https://github.com/XAMPPRocky/tokei/pull/1239) |
| XML | `.xsd` | [1398](https://github.com/XAMPPRocky/tokei/pull/1398) |

Three extensions now belong to another language: `.luau` moved from Lua to Luau, `.vy` from Menhir
to Vyper, and `.ha` from Headache, which is gone, to Hare.

In a diff, changed lines are code, and context lines and file headers are comments. A Bruno
file's `script:` and `tests` blocks count as JavaScript.

An extension alone decides the language, so Python pickles named `.pkl` count as Pkl, and any
`.conf` or `.t` file as Generic config or Perl.

## Checks

```bash
blood test
python3 scripts/compare.py --ref /path/to/rust/tokei --bin ./bokei DIR...
```

The reference tokei needs `--features all` for the YAML and CBOR cases. To compare the added
languages too, build it with this repository's `data/languages.json` as its `languages.json`. Diff
and Bruno also need the Rust code of tokei pull requests
[1332](https://github.com/XAMPPRocky/tokei/pull/1332) and
[1284](https://github.com/XAMPPRocky/tokei/pull/1284).

After changing `data/languages.json`, run `python3 scripts/gen_langs.py`, update `lang_count` in
`engine/engine.blood` and its test, and raise `CACHE_VERSION` in `src/cache.blood`.

## Release

Change `VERSION` in `src/main.blood`, commit, then push a tag with the same version, such as
`v0.2.0`. GitHub Actions runs the tests, builds the three archives and publishes the release.

## Known differences from tokei

- `--version` prints bokei's own version, then `(tokei 15.0.0)`.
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

Like tokei, blood-tokei is available under either the [MIT](LICENCE-MIT) or the
[Apache 2.0](LICENCE-APACHE) licence, at your option. tokei is copyright Erin Power;
`data/languages.json` is based on the file of that name in it. `vendor/walk` is a modified copy of
Blood's `walk` package, under its own [MIT licence](vendor/walk/LICENSE).

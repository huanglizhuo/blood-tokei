# Blood 版 tokei 实现计划

目标：行为与 tokei 15.0.0（`--features all`）一致；体积小于 4,240,064 字节（tokei 默认构建，仅 JSON）；大型仓库上比 Rust 版快 3 倍。

## 1. 基线（Apple M5 Pro，15 核，热缓存，`scripts/bench.py` 中位数）

| 语料 | 文件数 | 计入字节 | tokei 15.0.0 | blood-loc（官方示例） |
|---|---|---|---|---|
| cargo | 53,288 | 960 MB | 1198 ms | 702 ms (1.71x) |
| node | 55,746 | 408 MB | 989 ms | 762 ms (1.30x) |
| sdk | 36,399 | 356 MB | 1079 ms | 757 ms (1.42x) |

已测到的硬下限：本机只对 cargo 的 53,288 个文件做 `open+read+close`（C 程序，不解析、不遍历目录），最快约 480–490 ms（4 线程），线程更多反而变慢（5–8 线程 610–650 ms）。
所以在这几份“大量小文件”的语料上，逐个读文件时墙钟 3x（≤400 ms）看起来做不到；解析 CPU 则可以降得远超 3x。最终报告给实测值，不给推测值。

## 2. 目录与边界

```
workspace.blood  package.blood      工作区与程序包 `tokei`
engine/          包 `engine`：语言表、识别、计数。纯函数，无 IO        ← 工作包 A
  engine.blood     对外接口（已写好桩，签名冻结）
  langs.blood      由 scripts/gen_langs.py 生成，不手改
  syntax/counter/embed/jupyter/encoding *.blood
scripts/gen_langs.py  languages.json → engine/langs.blood              ← A
data/languages.json   从 tokei 复制                                     ← A
src/             包 `tokei`：CLI、配置、遍历、汇总、打印、序列化      ← 工作包 B
vendor/walk/     官方 pkg/walk（MIT）的拷贝，`.rgignore` 已改为 `.tokeignore`  ← B
scripts/bench.py  scripts/compare.py   基准与逐参数对照（已写好）
```

两包只通过 `engine/engine.blood` 的公开签名相接；需要改签名先报告，不要自行改。

## 3. 必须复刻的语义

行为的唯一依据是 tokei 源码与 `tokei-all` 的实际输出；下面是容易漏的点，不能代替读源码。

### A. 引擎（src/language/{syntax,language_type,embedding}.rs、language_type.tera.rs、build.rs）

- **语言序**：`languages.json` 的 key 按字节序（ABNF, AWK, Abap, …），id 即该序。
- **生成表**：`quotes`、`verbatim_quotes` 按最大长度降序；`multi_line_comments` 保持 JSON 顺序（build.rs 排的是不存在的 `multi_line`）。`important_syntax` = quotes + doc_quotes + multi_line + nested 的起始串 + 显式 `important_syntax` + html 类的 `"<tag"`；不含 verbatim 与行注释。
- **识别**：小写文件名 → `path_suffixes` → 小写扩展名 → 无扩展名时看 shebang（前 128 字节、首行须是合法 UTF-8、按空白分词；`#!/usr/bin/env` 后的词按前缀匹配）。`#!/usr/bin/env -S python3` 不算 Python。`.bashrc` 这类名字没有扩展名。match 分支按语言序先到先得。
- **from_name**：供 `-t` 与配置用的是 `FromStr`：整体小写后只比显示名（有 `name` 用 `name`，否则用 key）。配置文件走 serde：key 或显示名，区分大小写。因此接口有 `from_name`（FromStr）与 `from_config_name`（serde）两个。
- **空白** = 空格与 0x09–0x0d；按 `\n` 切行；除 FortranModern/FortranLegacy 外先 trim。
- **普通模式的行**：空 → blanks；不含 important_syntax → literate 或以行注释开头算 comments，否则 code；其余逐字节分析。
- **逐字节分析**：窗口是 `lines[i..]` 直到全文结尾，不是到行尾；顺序为：窗口全空白则停 → 字符串结尾/转义 → 多行注释结尾 → 在字符串内则跳过 → 嵌入语言 → 字符串起始（doc → verbatim → 普通）或多行注释起始 → 行注释则停。命中后跳过其长度。
- **转义**：`\\` 跳 2；`\`+字符串起始串跳 2；在字符串外也生效；`quote_is_verbatim` 为真时关闭，且 verbatim 字符串结束后不清零，要到下一个字符串开始才变。
- **多行注释**：非嵌套语言已在注释中时，起始串仍返回长度但不入栈；`nested_comments` 里的对始终可入栈。
- **行归类**：注释内空行算 comments，字符串内空行算 code；doc 字符串只有 `doc_strings_as_comments` 时算注释。
- **嵌入语言**（仅在不处于字符串/注释时）：Markdown/UnrealDeveloperMarkdown 围栏、Rust `///` `//!`、LinguaFranca `{= =}`、HTML 类的 script/style/template。正则按行匹配并以精确起点查表；第 1 捕获组的起点也算。细节照 `embedding.rs`。正则手写成匹配函数，不引入 `pkg/regex`（体积）。
- **Jupyter**：`metadata.kernelspec` 与 `language_info` 都必须有；语言取 kernelspec.language → language_info.file_extension → Python；解析失败返回全零；单元格同时计入 blobs 与父级。
- **编码**：UTF-8/UTF-16 BOM 嗅探并转码（`encoding_rs_io` 默认行为，坏序列 → U+FFFD）；`\r\n` 正常。
- `parse_from_slice` 的 simple/rayon 双路与单路一遍等价，只写一遍。

### B. 外壳（src/{cli,cli_utils,main,input,config,sort,stats,consts}.rs、utils/fs.rs、language/{mod,languages}.rs）

- **遍历** = `ignore` 0.4 的 `WalkBuilder` 语义：`ignore = !no_ignore`；`ignore_dot = ignore && !no_ignore_dot`；`ignore_vcs = ignore && !no_ignore_vcs`；`.tokeignore` 仅在 ignore_dot 时读且优先于 `.ignore`；`.gitignore` 只在 git 仓库内生效（`GitIgnorePolicy.RepoOnly`）；`parents = ignore && !no_ignore_parent`；`--exclude P` 等于相对 cwd 的覆盖规则 `!P`，优先级最高；只数普通文件，不跟随符号链接（但命令行直接给出的路径按 ignore 库处理）；`-t` 在识别后、读取前过滤；读取失败将语言标为 inaccurate 并在 stderr 报错。
- **路径输入**：不存在 → `Error: 'x' not found.`，退出码 1。报告名 = 输入路径 + 相对路径（`.` → `./a/x.c`，`a` → `a/x.c`）。重复或重叠的输入照样重复计数。
- **CLI**：全部选项、冲突、`-t=Rust,C`、`--opt=value`、短选项连写、`--` 等 clap 行为。`-h`、`-V` 输出逐字节相同。参数错误退出码 2，首行 `error: …` 相同；clap 的“相似参数”提示可省。
- **配置**：`tokei.toml` 否则 `.tokeirc`；cwd > home > `$XDG_CONFIG_HOME`/`~/.config`；整份解析失败则忽略该文件。只需这些键的 TOML 子集，但其他合法内容不得让它报错。
- **`--input`**：校验 JSON/CBOR(hex)/YAML 后合并是空操作（`Languages += map` 只更新已有语言，而此时为空）；解析失败打印错误并退出 1。`stdin` 从标准输入读；不是文件则把参数本身当内容。
- **表格**：两组输出（无子语言的在前，`-C` 时全部归前组）；全零且无子语言的不显示但计入 Total 的文件数；列宽、截断加 `|`、`|-` 子行、`(Total)`、`-- path ---`、`(!)`、inaccurate 提示行照 cli_utils.rs。Rust 的 `{:<n}` 按字符数补齐，截断判断按字节长度，两者混用处照抄。
- `-f` 未排序时按 `PathBuf` 的 `Ord`：逐个路径分量比较，不是整串字节序。`-r` 反转语言序列，不反转文件序列。
- **颜色**：`colored` 规则：`CLICOLOR_FORCE` → `NO_COLOR` → `CLICOLOR` 且 stdout 是终端。
- **数字格式**：`-n` 作用于哪些列照抄（`Report` 的 Display 不走数字格式）。
- **序列化**：紧凑 JSON 无结尾换行；YAML 与 CBOR(hex) 按 serde_yaml / serde_cbor 的输出规则（引号、不定长外层 map、浮点无关）。语言 key 用 `lang_key`。
- `--streaming simple|json` 逐文件输出后即退出。`-v`：1 级未知扩展名等 warn，照 env_logger 格式（时间戳除外）。
- 输出对文件顺序确定：报告按路径排序。

## 4. 性能设计（实现阶段先搭好骨架，精调在第 6 步）

- 遍历沿用 blood-loc 的多 worker 目录任务队列：`openat` + `getattrlistbulk`（`want_meta`）一次拿到名字、类型、大小；零字节文件不打开；被 `-t` 过滤的不打开；不额外 `stat`。
- 打开文件的并发度与解析并发度分开成两个常量，便于调；每个 worker 复用一个读缓冲区。
- 引擎每次计数零分配（无 blob 时）。每种语言一份预计算 `Syntax`：256 项字节类表（重要起始字节、空白、反斜杠），SIMD 找行尾与候选字节；只有候选命中时才比较完整 token。
- 每个 worker 自己累计，最后合并；不用全局锁。
- 二进制：不引入 `pkg/regex`、`pkg/cli`、`pkg/yaml`、`pkg/cbor` 的整包；`--lto`、strip 在最后评估。

## 5. 分工（两个 Sonnet 5.6，并行，文件不重叠）

- **A 引擎**：在自己的拷贝 `$T/wa` 里开发，能 `blood check` 且测试通过才把 `engine/ scripts/gen_langs.py data/` 同步回本目录。首个里程碑是语言表 + `detect`，尽早同步给 B。
- **B 外壳**：直接在本目录开发，只写 `src/`、`vendor/walk/`。引擎未就绪时用桩（C、Rust）先跑通。

## 6. 验收

1. `blood check`、`blood lint`、`blood test` 干净（vendor/walk 自带的 advice 除外）。
2. tokei 的 `tests/data`（206 项）与 `tests/embedding` 逐文件与 `tokei-all -o json` 相同。
3. `scripts/compare.py` 全部参数组合在 tokei 仓库、blood 仓库、`$T/q`、`tests/data` 上零差异；`--quick` 在 cargo/node/sdk 三份语料上零差异。
4. 体积 < 4,240,064 字节。
5. 之后由主模型调优：`blood profile` 定位，语义由第 2、3 条守住；报告三份语料及小仓库的实测倍数。

## 7. 调优方向（第 6 节第 1–4 条通过后才开始）

每项单独改、单独用 `scripts/bench.py` 测，没有可测收益就撤回；每次改完重跑 `compare.py`。先 `blood profile` 再决定顺序。

| 方向 | 状态与做法 | 预期作用 |
|---|---|---|
| 批量遍历目录 | 已在设计内：`getattrlistbulk` 一次取名字、类型、大小、mtime | 减少遍历的系统调用；空文件不打开 |
| SIMD 扫描换行与注释分隔符 | 已在设计内：行尾与候选字节同一遍扫出位图，只在候选处比较 token | 降解析 CPU |
| 按语言类型选专用解析器 | 新增：按语法特征分类（无多行注释、仅 `//` + `/* */` + 引号、嵌套、嵌入等），不按语言逐个写 | 降解析 CPU |
| 相似语言编译期特化 | 与上一项一起做：同一份泛型代码按特征实例化；特化数量受体积目标约束 | 降分支开销 |
| 减少完整文件复制 | 每 worker 复用读缓冲区，仅 UTF-16 转码时复制；mmap 已测过，对小文件无收益 | 降内存带宽与分配 |
| 持久化文件级统计缓存 | 新增，见下 | 重复运行时跳过 `open`，唯一能绕过第 1 节 480 ms 下限的方向 |

持久化缓存的约束：

- 键：设备号 + inode + 大小 + mtime(ns) + ctime(ns) + 语言 id + 影响计数的选项 + 引擎版本；任一不同即重算。需先确认 `getattrlistbulk` 能一并取到这些属性。
- tokei 没有此功能，会在用户磁盘上写文件，所以默认关闭，用显式选项开启；默认行为、输出与 `-h` 仍与 tokei 一致（新选项不列入 `-h` 时须在 README 说明）。
- 缓存损坏、不可写、版本不符时静默退回全量计算；写入用临时文件 + rename。
- 基准分开报告：无缓存、首次建缓存、命中缓存。命中缓存的倍数不得当作“3 倍于 tokei”的主结论。

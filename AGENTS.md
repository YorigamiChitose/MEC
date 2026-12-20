# MEC 仓库规则（人类 + AI 共同遵守）

> 本文件对仓库内所有 AI 助手（pi / Claude / Copilot / Cursor …）与人类协作者生效，动手前必须完整阅读。
> 用户最新指令优先于本文件；冲突时按用户指令执行，并同步更新本文件（§8 记录变更）。
> **冻结项**：§1 目录结构、§2 命名、§5 git 规则。改动需用户明确同意。

## 1. 目录结构（冻结）

```
MEC/
├── .gitignore                ✅ 根白名单：根文件 / common / results + 放行日期目录名
├── AGENTS.md                 ✅ 本规则
├── INDEX.md                  ✅ 实验索引（每次实验一行）
├── flake.nix                 ✅ Nix devShell：python + uv + just（唯一环境入口）
├── flake.lock                ✅ 锁定的 nixpkgs
├── .envrc                    ✅ direnv 钩子：use flake
├── justfile                  ✅ 顶层入口：default / new / sync / run / clean / clean-all
├── pyproject.toml            ✅ 全项目唯一依赖清单
├── uv.lock                   ✅ 锁定版本
├── .venv/                    ❌ 全项目共用的虚拟环境，`just sync` 维护
│
├── YY-MM-DD/                 ✅ 每次实验一个，如 26-12-02；内部由自己的 .gitignore 全权管理
├── YY-MM-DD_<slug>/          ✅ 同一日期的附属实验，如 26-12-02_analysis（纯分析、无新数据）
│   ├── ref/                  ❌ 跨实验取数区（由 just 重新生成），不入库
│   ├── .gitignore            ✅ 日期白名单（唯一真源，§5.1）
│   ├── justfile              ✅ 该实验的 run / clean，由顶层 just 调用
│   ├── raw/                  ✅ 原始数据：只读、全量入库
│   ├── code-draft/           ✅ 初步代码（入口 main.py）
│   │   └── output/           ❌ 生成物，代码运行时创建
│   ├── code-final/           ✅ 最终代码（入口 main.py）
│   └── docs/                 ✅ 文档，README.md 必备
│
├── common/                   ✅ 跨实验通用资产，一律按子目录分组
│   ├── code/<group_slug>/    ✅ 通用代码库
│   ├── data/<group_slug>/    ✅ 通用数据（原始 / 外部引用）
│   └── figures/<group_slug>/ ❌ 通用图片，一律由代码生成
│
└── results/                  ❌ 最外层「用户认可的结果」：<yy-mm-dd>_<slug>/
```

约束：

- **禁止**新增 / 删除 / 重命名顶层条目，或日期目录内的类别目录。确需增加（如 `notebooks/`），先获用户明确同意，再同步更新本节、对应 `.gitignore` 与 §8。
- `common/` 内必须分组：`common/<category>/<group_slug>/`，不得把文件直接放在 `common/<category>/` 根下。分组方案待定，新建分组目录前先问。
- 空目录不入库；禁止 `.gitkeep` 之类占位文件，需要目录时由代码 `mkdir -p`。

## 2. 命名与语言

### 2.1 日期目录

- 固定 `YY-MM-DD`（两位年 / 月 / 日，补零），例 `26-12-02`；新建前先 `date +%y-%m-%d`，用户指定时从其指定。
- 不接受变体：`26-12-2`、`2026-12-02`、`26_12_02`、`261202`、中文日期。
- 同一天多次实验共用一个日期目录，用 `raw/<两位序号>_<slug>/` 与 `docs/<两位序号>_<slug>/` 区分。
- 只有用户明确交付给 AI 的日期目录才可改动；其余日期目录一律不动（示例：`26-12-02/` 已交付）。
- **纯分析实验一律放"执行当天"的 `YY-MM-DD_analysis/`**（同一天多份用 `_<slug>` 区分，如 `26-12-02_analysis`）；
  即使分析的是别的日期的数据，也**不得**把脚本、图表、文档写进那个日期的目录——那些目录只放
  它们自己的采集与分析。

### 2.2 文件与目录名

- 目录与文件：`snake_case` + ASCII + 无空格；同一目录内不要混用 kebab-case。
- `raw/` 用短名 `recNN.mat`（按采集时间排序、两位序号），**原始文件名与采集时间必须写进该日期目录的
  `docs/manifest.csv`**；否则视为丢失溯源，不允许改名。
- 输出文件名必须带决定内容的关键参数：`bscan_B0.5T_T300K.png`。
- 顶层结果：`results/<yy-mm-dd>_<slug>/`，一个结果集一个目录。

### 2.3 语言（硬性）

- **路径与 git 元数据必须纯 ASCII**：目录名、文件名、扩展名、分支名、tag、commit message、PR 标题、输出路径。禁止中文、中文标点、空格。
- **文件内内容不受限**：`docs/*.md`、`INDEX.md`、`AGENTS.md`、AI 对话、代码注释、日志文案均可用中文。
- 代码标识符、CLI 参数名、配置项名推荐 ASCII；需中文命名先征得同意。

## 3. 每次实验的流程与最小交付物

**只有仓库根有 just 入口**，一律在仓库根执行（日期目录内不直接调 just）：

```bash
just                          # 列出全部 recipe
just new                      # 建今天的 YY-MM-DD/（含 .gitignore、justfile、output、raw 只读）
just new 26-12-05             # 指定日期
just sync                     # 同步唯一虚拟环境（根 .venv）
just run 26-12-02 --plot      # 运行某次实验（参数透传给该实验的 main.py）
just run all                  # 依次运行所有实验
just clean 26-12-02           # 清理某次实验的生成物
just clean-all                # 清理所有实验生成物 + results/、common/figures/、顶层缓存
```

分工：顶层 `run` / `clean` 只做转发，真正的执行逻辑写在 `YY-MM-DD/justfile` 的 `run` / `clean` 里；
`just new` 会从现有日期目录复制 `.gitignore` 与 `justfile` 当模板（新建后按需改新目录的 `run`）。
入口脚本固定命名 **`main.py`**。

1. 原始数据放 `raw/`（短名 `recNN.mat`），只读；原文件名与采集时间写入 `docs/manifest.csv`，
   来源、sha256、获取时间写入 `docs/README.md`。
2. 交付的压缩包：解压后按内容分类归位，**删除前**先征得用户确认并在 `docs/README.md` 记录原包 sha256。
3. 初步代码放 `code-draft/`，生成物写 `code-draft/output/`。
4. 定型后**复制**到 `code-final/`（不就地改写），入口脚本仍叫 `main.py`（依赖统一在仓库根，目录内不放 `pyproject.toml`），生成物写 `code-final/output/`。
5. `docs/README.md` 按 §7 写全，含参数、复现命令、结论。
6. `INDEX.md` 追加一行（日期目录 / 主题 / 状态 / 顶层结果 / 备注），状态取 `待整理` `初步` `已完成` `已中止` 之一。
7. 属于「最外层认可结果」的产物放 `results/<yy-mm-dd>_<slug>/`，并保证代码可重新生成。

一次实验可提交的最小集合：`raw/` + `code-final/` + `docs/README.md` + `INDEX.md` 索引行。

## 4. 可重复性（硬性）

### 4.1 产物

- `output/`、`results/`、`common/figures/` 中每个文件都必须能由仓库内代码一键重跑得到；生成命令写进 `docs/README.md`「复现」，且必须是**一条 `just` 调用**。
- 每个代码目录的入口脚本固定为 `main.py`；该实验的 `YY-MM-DD/justfile` 的 `run` 负责指出跑 `code-draft/` 还是 `code-final/`。
- 跨实验分析：只读其它日期目录的 `raw/` 与 `code-draft/output/`，产物写自己的 `output/`；
  需要上游结果时写进自己的 `ref/`（不入库），并用 `raw/inputs.toml` 记录路径 + sha256 做校验。
- 原始记录到"可分析片段"的整理（去坏文件、分场次、去重、拼接）必须是**代码里的一个步骤**，
  输出到 `output/`；禁止手工改名、手工拼接或手工删记录。拼接只在重叠可验证时进行（见 §9）。
- 代码禁止硬编码绝对路径；用 `pathlib.Path(__file__).resolve().parents[n]` 定位，输出默认写到自己所属的 `output/`，并支持 `--out` 覆盖；脚本自己 `mkdir -p` 输出目录。
- 随机性固定种子（默认 `0`）并写入文档；多组统计显式列出种子列表。
- `output/` 内文件禁止手工编辑：要改就改代码重跑。
- **处理与绘图分离**：数据处理阶段把结果写成 `output/*.json`（指标、模板、必要波形），
  绘图阶段**只读该 JSON**、不再重算；原始数据未变时只重绘即可（本项目约定 `--stage plot`）。
  绘图代码里出现"重新计算指标"的调用视为违规。
- 出图用 `savefig`，PNG **默认 300 dpi**（必要时另存 `.pdf`/`.svg`）；禁止依赖 `plt.show()`。因数据尺寸或历史原因用其他 dpi 时，在 `docs/README.md` 注明。
- 数值产物（CSV/JSON）应可逐字节或逐值复现；图片、PDF 受字体与渲染版本影响，通常只保证形态一致。

### 4.2 环境与依赖

- 唯一环境入口是仓库根 `flake.nix`：提供 `python3.13` + `uv` + `just` + `git`，并用 `LD_LIBRARY_PATH` 注入 `stdenv.cc.cc.lib`、`zlib`、`freetype`，让 PyPI manylinux wheel 能在 NixOS 上加载。`flake.lock` 必须入库。
- 进入环境：`nix develop`，或启用 direnv 后 `direnv allow` 一次，之后 `cd` 进仓库自动进入。**不在 devShell 里直接 `uv run` 会因缺系统库报错**。
- **全项目共用一个虚拟环境**：依赖清单只有仓库根 `pyproject.toml`，锁文件 `uv.lock`（必须入库），环境是根 `.venv/`（不入库）。日期目录、代码目录**不得**再出现第二份 `pyproject.toml` / `uv.lock` / `.venv`——否则 uv 会选错环境。
- 依赖变更流程：改根 `pyproject.toml` → `just sync`（自动 `uv lock`）→ `uv.lock` 的改动单独提交。
- 运行：`just sync` 一次，之后在仓库根 `just run <date> [args...]`（内部 `uv run --project <repo> python main.py`）。
- 禁止 `pip install` 到全局环境、禁止手工 `python -m venv`、禁止依赖未记录的全局状态。
- 禁止绕过 `just` 在终端里手敲 `uv run` / `mkdir` / `chmod` 组合；新需求就加一条 recipe（顶层通用逻辑进顶层 justfile，实验专属逻辑进该日期目录的 justfile）。

## 5. Git 规则

**白名单模式 + 两级职责**，全仓库只有这两级 `.gitignore`：

| 文件 | 职责 |
| --- | --- |
| 根 `.gitignore` | 根文件、`common/`、`results/`，并放行日期目录**本身** |
| `YY-MM-DD/.gitignore` | 该日期目录内的所有文件 |

### 5.1 忽略规则

- 规则文件本身是唯一真源，不要在文档里抄一份；新增需入库的文件/目录时，在对应 `.gitignore` 加一行放行。
- **没放行 = 不会提交**：`git status` 也看不到被忽略的文件，加完文件后用 `git check-ignore -v <path>` 验证。
- 根 `.gitignore` 不写针对日期目录内部的规则（如全局 `output/`）；日期目录内的一切排除只写在它自己的 `.gitignore`，保持两级互不干扰。
- `common/`、`results/`、`code-draft/`、`code-final/` 等子目录**不得**再建 `.gitignore`。
- 修改 `.gitignore` 属冻结项变更，需用户确认，提交信息 `chore: update gitignore allowlist`。
- 禁止 `git add -f` 绕过规则。

### 5.2 Commit message：Conventional Commits v1.0.0

遵循 <https://www.conventionalcommits.org/en/v1.0.0/>，**必须英文（ASCII）**，一次提交只做一件事。

```
<type>[(scope)][!]: <description>

[optional body]

[optional footer(s)]
```

- `type`：`feat` `fix` `docs` `style` `refactor` `perf` `test` `build` `ci` `chore` `revert`。
- `scope` 小写 ASCII，用日期目录或模块名：`feat(26-12-02): add bscan pipeline`。
- `description` 祈使句、小写开头、无句号、≤72 字符；正文说明「为什么」。
- 破坏性变更用 `type(scope)!:` 或 footer `BREAKING CHANGE: <说明>`；footer 可用 `Refs:` / `Closes:`。

```
docs: freeze experiment layout rules

Describe per-date directories, reproducibility requirements and
commit conventions.

Refs: 26-12-02
```

### 5.3 入库范围与禁忌

- 入库：源码 / 脚本 / 配置 / 文本 / Markdown + `raw/` 原始数据。
- 不入库：`output/`、`ref/`、`results/`、`common/figures/`、`.venv/`、缓存、日志、模型权重、>10MB 中间二进制。以上均为可安全再生成内容，`just clean-all` 会整目录清掉，由代码重新生成。
- 单文件 >10MB：先询问用户，优先 git-lfs，或放仓库外并在 `docs/README.md` 记录来源 + sha256。
- 禁止 `git add -A` / `git add .` 盲提交，用显式路径。
- 禁止 `push --force`、禁止改写已推送历史；`git init` 之外的仓库级操作（删分支、`reset --hard`、`clean -fd`）需用户同意。
- 默认线性提交在默认分支；需要分支时先问。

## 6. AI 行为约定

- 动手前：`ls` 目标目录，读 `AGENTS.md`、`INDEX.md`、目标日期目录的 `docs/README.md`，并 `git log --oneline -5` 看近期上下文。
- **规范未覆盖就停下来问**：新目录、新类别、新依赖、新工具链、删除/移动用户文件、改忽略规则、动 `raw/`、动 `common/`、写 `results/`、修改本文件。
- `raw/` 只读：可读不可改、不可删、不可覆盖；清洗/转换一律输出到 `output/`。
- `code-draft/` 与 `code-final/` 分开：不得就地改动已定型的代码，改动通过复制 + `docs` 记录。
- 复用 `common/code/` 中被认可的模块，不重复造轮子；写最少够用的代码。
- 提交前自检：`git status --short --ignored` 看清改动与被忽略项，`git ls-files | LC_ALL=C grep -P '[^\x00-\x7F]'` 必须为空，message 合规；不确定就问。
- 任务结束必须汇报：新增/修改/删除的文件清单 + 复现命令 + 待确认事项，并更新 `INDEX.md` 与 `docs/`。

## 7. `docs/README.md` 模板

````markdown
# <yy-mm-dd> <实验主题>

## 目标
## 数据
- 文件：`../raw/xxx`，来源：，sha256：，获取时间：
- 格式 / 字段说明：
## 方法
## 参数与环境
- 参数表（含随机种子）：
- 环境：`nix develop`（仓库根 `flake.nix`）+ uv，依赖见仓库根 `uv.lock`
## 复现
```bash
just sync                 # 同步唯一虚拟环境
just run <yy-mm-dd>       # 参数透传给该实验的 main.py
```
## 结果
- 产物清单（相对路径）：
## 结论与遗留问题
## 变更记录
````

## 8. 变更记录

| 日期 | 变更内容 | 确认人 |
| --- | --- | --- |
| 26-12-02 | 初版：目录结构、日期命名、可重复性、git 与 AI 行为约定 | 用户 |
| 26-12-02 | 迭代：白名单 git（根 + 日期两级）、Conventional Commits、ASCII 仅限路径与 git 元数据、去除 `.gitkeep`、Nix flake devShell + uv（`pyproject.toml`/`uv.lock`）、`.envrc` | 用户 |
| 26-12-02 | 梳理：目录树合并入库标记并删去重复表格，ignore 规则不再在文档中复写，环境/产物拆分小节，合并流水账式变更记录，新增 §9 已知陷阱 | 用户 |
| 26-12-02 | 引入 `just`（`justfile` + devShell 提供）：建骨架、同步依赖、跑 python 与传参、体检、清理统一走 recipe；禁止手敲 `uv run`/`mkdir` 组合 | 用户 |
| 26-12-02 | just 简化为"当前目录"模型：recipe 不再收路径参数，入口脚本固定 `main.py`，devShell 注册 recipe 补全 | 用户 |
| 26-12-02 | 虚拟环境改为全项目共用：根 `pyproject.toml` + `uv.lock` + `.venv/`，日期目录内不再有环境文件 | 用户 |
| 26-12-02 | just 改为顶层入口 + 日期子 justfile：顶层仅 default/new/sync/run/clean/clean-all，`run` 必须带参数（日期或 `all`），实际执行由 `<date>/justfile` 决定 | 用户 |
| 26-12-02 | `clean-all` 纳入顶层 `results/` 与 `common/figures/`（二者均视为可安全再生成） | 用户 |
| 26-12-02 | `raw/` 改为短名 `recNN.mat` + `docs/manifest.csv` 溯源；新增"原始记录 → 可分析片段"预处理步骤（去坏文件/分场次/去重/可验证拼接），禁止手工整理 | 用户 |
| 26-12-20 | 纯分析实验统一放"执行当天"的 `YY-MM-DD_analysis/`，不得写进其它日期的目录 | 用户 |
| 26-12-02 | 允许 `YY-MM-DD_<slug>/` 附属实验目录（如 `26-12-02_analysis`）；跨实验取数写入其 `ref/`（不入库，由 just 重新生成），入口脚本支持 `--out` | 用户 |

## 9. 已知陷阱（实际踩过）

1. **`git add -A` 会吞掉不相关改动**：曾把实验目录的改动混进 direnv 提交，只能用 `reset --soft` 拆分。永远用显式路径。
2. **白名单下"没放行"是静默失败**：文件不会报错，只是永远不入库；新增文件后必须 `git check-ignore -v` 验证。
3. **两级 ignore 越界**：根 `.gitignore` 里写 `output/` 之类规则会跨越日期目录自治，导致"某些日期产物被忽略、某些没有"的诡异差异。
4. **空目录会消失**：`git rm` 删掉目录中最后一个文件时 git 会连带删除该空目录（`common/code`、`common/data` 曾消失），本地 `mkdir -p` 重建即可。
5. **NixOS 上 PyPI wheel 缺系统库**：不在 devShell 内运行会报 `libstdc++.so.6: cannot open shared object file`（numpy 等）。
6. **`nix develop` 只认已入库的 `flake.nix`**：新写的 flake 未 `git add` 时会报 "not tracked by Git"。
7. **PNG 不是位级可复现**：matplotlib 版本 / 字体不同即字节不同，只保证形态一致；跨机器复现要靠 `flake.lock` + `uv.lock` 双锁。
8. **`chmod a-w` 只是本地护栏**：git 不保存普通文件的写权限，真正的保护来自"不改 raw"这条规则与提交审查。
9. **历史代码未必合规**：`26-12-02/code-draft/fit_magnet.py` 默认输出到脚本目录、dpi=150；提升到 `code-final/` 时必须改为写 `output/`、`mkdir -p`、300 dpi，并在 docs 记录差异。
10. **just 的每行 recipe 独立 shell**：`cd X` 写在上一行不会影响下一行（`clean` 曾因此误判目录）。需要切换目录时把 `cd` 与命令用 `&&` 写在**同一行**；需要真正写脚本时用 shebang 行（`run` / `clean-all` 就是这么写的）。
11. **环境只能有一份**：日期目录里残留第二份 `pyproject.toml` / `.venv` 时，`uv run` 会挑最近的 project，导致"装了的包import不到"。依赖只在根 `pyproject.toml` 增删。
12. **"±1 count 同索引吻合率高"不等于重复**：ADC 噪声小、信号缓慢漂移时，非相邻记录的基线吻合率约 28 %，
    相邻记录能到 60–88 %，但按时间推算的位移处吻合率只有 0.22–0.28。判重与拼接必须用严格判据
    （去噪波形相关 ≥ 0.95 / 逐点吻合 ≥ 0.95），否则会把"相似"当成"同一段"。
13. **`just` 变参不做 shell 引用**：`*args` 会以空格拼接后原样塞进 shell，含空格/引号的参数会散架（`just py ... -c "a; b"` 就是这么炸的）。这类场景用固定单参数 recipe（`py` 已用 `quote()`），或把复杂逻辑写进脚本/文档，不要堆在 justfile 里。
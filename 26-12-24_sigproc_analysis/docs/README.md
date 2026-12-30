# 26-12-24 论文「数据采集与处理」一节的两张图与表 1

## 目标

为论文 §V-G-3)（人体 MEC 测量 — 数据采集与处理）提供两幅图和一张参数表，使该节的每一条论证
都能落到图或表上：

- **图 13（三组伪影）**：三种条件**竖排**（空白 / 小磁铁 / 平板）× 两列（4 周期码值 | 5 采样相位偏置），
  按双列排版的单栏宽设计 → 支撑"该成分三组都有、周期恒为 5 个采样点、幅度随条件相差约 4 倍"。
  码值曲线已去单点尖峰（空白 6 点、平板 1 点、小磁铁 0 点），否则几个向下尖峰会把纵轴压平。
- **图 14（处理链）**：去尖峰 → 去 fs/5 → 平滑与低通 → 相位折叠 四步的中间结果 →
  支撑"顺序不可交换"与"按 5 相位减除"。
- **表 1**：采集 / 整理 / 处理 / 定周期与指标四块共 17 行 → 正文不再罗列参数。

本目录只做取数与绘图，不产生新的物理结论；所有数值都来自上游实验，且与
`26-12-20_analysis` 的三组对照逐位对齐（脚本内有断言）。

## 数据

- 输入（只读，不复制数据，sha256 见 [`../raw/inputs.toml`](../raw/inputs.toml)）：
  - `26-11-15/raw/`（小磁铁）、`26-11-21/raw/`（平板）、`26-12-20/raw/`（空白）
- 中间产物（`../ref/`，不入库，由 `just run` 自动重新生成）：

| ref 产物 | 来源命令 |
| --- | --- |
| `ref/mec15/{metrics.csv,best_segment.csv,segNN.mat}` | `just run 26-11-15 --out ref/mec15` |
| `ref/mec21/…` | `just run 26-11-21 --out ref/mec21` |
| `ref/mec20/…` | `just run 26-12-20 --out ref/mec20` |
| `ref/analysis_ref.json` | 复制 `26-12-20_analysis/code-draft/output/analysis.json`（交叉校验用） |

- 字段：`metrics.csv` 为逐片段指标（`art_p2p`、`spikes`、`p`、`r`、`p2p`…）；
  `segNN.mat` 为该片段合并后的 750 点 `uint8` 码值序列（变量 `p`）。

## 方法

**示例片段的选择准则**（写在 `main.py: pick_example()` 里，换数据会自动重选，不做手工指定）：
伪影可辨（`art_p2p` ≥ 5 码值）、质量可用（逐搏相关 `r` ≥ 0.85）、去尖峰确实起作用
（被替换的点 1–8 个）、不含饱和或大幅瞬变（|x − 中位| ≤ 70 码值）。满足者在三组中取 `r`
最大者，本次为**空白对照组 `seg20`**（rec20，p = 79.0 点、r = 0.91、峰谷差 5.68、伪影 5.2、
6 个点被替换）。

> 为什么不用小磁铁组：小磁铁组里伪影最强（13–15）的片段全部伴随一次饱和/大幅瞬变，
> 会让图 (a) 的纵轴被一个尖峰压平，反而看不清其余波形。

**图 13 的数值来源**：`raw` 取 `ref/mecXX/best_segment.csv` 的 `raw_counts`，
4 周期窗口与 5 相位模式用与 `26-12-20_analysis` 完全相同的定义（`E.patq`），
脚本对该两份结果的偏差设了断言（窗口逐点 ≤ 5e-3、模式峰谷差 ≤ 5e-3），因此正文引用的
3.8 / 15.7 / 4.0 与 1.25 / 9.31 / 2.80 可追溯到同一份数据。

**处理与绘图分离**：`--stage process` 把图 14 四步的全部中间量（原始、去尖峰后、扣伪影后、
平滑低通后、逐搏矩阵、模板、±1SD、心搏起点）写进 `chain.json`；`--stage plot` 只读该 JSON，
不重算任何一步。

**字体**：与论文一致，西文 Times New Roman（`MEC_SERIF_LATIN_DIR`）+ 中文思源宋体
（`MEC_SERIF_CJK_DIR`），由 devShell 注入；缺字体时脚本直接报错，不静默回退到 sans。

## 参数与环境

| 项 | 取值 |
| --- | --- |
| 采样率 | fs = 125 Hz（硬件确认） |
| 伪影周期 | 5 个采样点（名义 fs/5 = 25 Hz） |
| 折叠相位分辨率 | 160 点/搏 |
| 图表分辨率 | 300 dpi（`savefig`） |
| 随机性 | 无 |
| 环境 | `nix develop`（仓库根 `flake.nix`）+ uv，依赖见仓库根 `uv.lock` |

## 复现

```bash
just sync
just run 26-12-24_sigproc_analysis          # 重建 ref/ + 计算 + 出图 + 写表 1
just -f 26-12-24_sigproc_analysis/justfile plot   # 只重绘（读 chain.json）
just -f 26-12-24_sigproc_analysis/justfile package  # 打包：纯文字稿 + 重命名图片 + 表 1 CSV
just clean 26-12-24_sigproc_analysis        # 清 ref/ 与 output/
```

单编预览论文片段（可选）：

```bash
cd .. && typst compile --root . \
  --font-path "$MEC_SERIF_LATIN_DIR" --font-path "$MEC_SERIF_CJK_DIR" \
  26-12-24_sigproc_analysis/docs/preview.typ /tmp/section3.pdf
```

## 结果

- `code-draft/output/fig_artifact3.png` — 图 13，3 行（空白 / 小磁铁 / 平板竖排）× 2 列（4 周期原始码值 | 5 采样相位偏置），单栏宽
- `code-draft/output/fig_chain.png` — 图 14，四面板处理链（示例为空白组 seg20）
- `code-draft/output/chain.json` — 两幅图与表 1 的全部数值
- `code-draft/output/table1.csv` — 表 1 的机器可读副本
- `docs/section3_acquisition.typ` — 论文片段（含图 13、图 14、表 1）
- `docs/section3_acquisition.txt` — 同一段的纯文字稿（无排版标记，含表 1 的等宽文本版）
- `code-draft/output/26-12-24_section3_acquisition.zip` — 交付包：纯文字稿 +
  `fig13_artifact_fs125_5samples_3conditions.png` + `fig14_chain_fs125_blank_seg20_4steps.png` +
  `table1_acquisition_processing_params.csv`（由 `just … package` 生成，clean 时一并删除）
- `docs/preview.typ` — 单独编译片段用的包装文件

## 结论与遗留问题

- 图 13 的伪影模式仍由**原始**码值按相位取中位（单点尖峰不进中位，故正文的 3.8 / 15.7 / 4.0 不变，
  脚本里的断言也仍成立）；绘图时才另做去尖峰 —— 显示与统计用的是两条不同的中间量，说明写在图注里。
- 图 13 与图 14 都按单栏宽（≈8.6 cm）设计，双列排版时 `width: 100%` 即一栏；单列排版需把
  图 14 改回 58%。`docs/preview.typ` 已按双列（`columns: 2`）预览。
- 三组的伪影**周期相同但模式波形不同**（空白与平板是缓慢的小台阶，小磁铁是幅度近 4 倍的
  大台阶），因此"扣除模式不能全场共用"这一点有直接图证；正文不要写成"三组模式形状一致"。
- 示例记录取空白组，图注已注明"同一流程用于三组"；若审稿人要求"必须用有磁场的组做示例"，
  可改 `pick_example()` 的准则，但需接受饱和瞬变压平纵轴。
- 图 14 为单栏宽设计（3.4 in ≈ 8.6 cm），双列排版 `width: 100%` 即一栏；单列排版若改回
  `width: 58%` 会偏小，需要时按通栏重排版面（横排 2×2，需重画）。
- 片段编号与图号约定：图 11 = 三种条件实测场景、图 12 = 场分布、**图 13 = 三组伪影、
  图 14 = 处理链**；结果段的波形与折叠顺延为图 15、图 16。

## 变更记录

- 26-12-28：按确认的 MEC 采样率 125 Hz 更新（fs/5=25 Hz、低通 ≈12.5 Hz、断段 6 s；25 Hz 谱幅改为 1.25 / 9.31 / 2.80）。

- 26-12-24：建目录；定示例片段选择准则；出图 13/图 14 与表 1；写论文片段与预览包装。
- 26-12-24：修图 14 的 (b) 面板——原先画的是"原始 vs 扣伪影"，与 (a) 的去尖峰步骤冲突，
  改为"去尖峰后 vs 再扣伪影"，与处理顺序一致。
- 26-12-24：图号按出现顺序对调（伪影图在前为图 13，处理链图在后为图 14）。
- 26-12-24：补纯文字稿 `docs/section3_acquisition.txt` 与 `package` recipe（图片按关键参数重命名后打包）。
- 26-12-24：图 13 改为三行（三种条件竖排）× 两列，按双列排版单栏宽重画；空白组的向下尖峰在图
  中去除（伪影模式仍按原始码值统计，数值不变）；图 14 宽度改为 100%（双列一栏）。
- 26-12-24：表 1 改为三列（类别独占整行），使其在一栏内不溢出。
- 26-12-28：按确认的 MEC 采样率 125 Hz 重跑（`just run 26-12-20_analysis` → `just run 26-12-24_sigproc_analysis`）；
  示例片段改判据后为空白组 seg20；图 13 改为三行 × 两列竖排、单栏宽；表 1 与正文 25 Hz 谱幅更新为
  1.25 / 9.31 / 2.80（与 `26-12-20_analysis` 的 `fs5_line_amp` 一致）。

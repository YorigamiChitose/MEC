# 26-12-20_analysis 三组对照与伪影/噪声分解

## 目标

1. **三组对照**：空白（无磁场）/ 小磁铁 / 平板磁铁，比较周期、峰谷差、电极处场强、SNR，
   并做伪影与噪声分解 → 见 [`COMPARISON.md`](COMPARISON.md)；
2. （后续）在不改动采集硬件的前提下，评估哪些降噪/优化思路能提升 MEC 信号 SNR。

两篇参考文献与其采集链路对比见 [`REFS.md`](REFS.md)。

## 数据

- 参考文献：`raw/refs/`（两篇 PDF，已重命名 ASCII 并设只读），
  文本提取在 `ref/papers/`（不入库），链路对比见 [`REFS.md`](REFS.md)
- 跨实验取数：`../ref/`（不入库），由 `justfile` 的 `ref` 配方重新生成
  - `ref/mec15`、`ref/mec21`、`ref/mec12`、`ref/mec20`（26-12-20 空白）：最优段波形与指标
  - `ref/mag_small`、`ref/mag_plates`：两幅磁场分布
- 上游来源：`26-11-15`、`26-11-21`、`26-11-12`、`26-12-20`、`26-12-02`、`26-12-01`

## 方法

- **三组对照（已实现）**：每组取最优段 → 4 周期原始图 / 相位折叠图 / 频谱；
  计算周期、模板 p2p、电极处场强、SNR（假设搏动即血流），并分解 fs/5 伪影、
  残差噪声、单点尖峰、基线漂移。
- 采样率与滤波参数：`FS = 125 Hz`（硬件确认）；其余点域参数沿用 `common/code/mec_ecg`。
- 后续候选方向：锁相/相位平均、正反相减、fs/5 伪影建模与陷波、差分与共模抑制。

## 参数与环境

- 环境：`nix develop`（仓库根 `flake.nix`）+ uv，依赖见仓库根 `uv.lock`
- 随机性：待定（若用噪声仿真需固定种子）

## 复现

```bash
just sync
just run 26-12-20_analysis                 # ref（上游取数）+ 处理（写 JSON）+ 绘图
just -f 26-12-20_analysis/justfile plot    # 只重绘：复用 output/analysis.json，不重算
just clean 26-12-20_analysis               # 清理 ref/ 与 output/
```

处理与绘图是分开的两段（`main.py --stage process|plot|all`）：

| 阶段 | 输入 | 输出 |
| --- | --- | --- |
| `process` | `../ref/` 的最优段与场图 | `output/analysis.json`（指标 + 4 周期原始窗口 + 折叠矩阵 + 模板）、`cases.csv` |
| `plot` | `output/analysis.json` | 9 张单图 + `noise_budget.png` |

原始数据没变时只需 `--stage plot`，不会重复计算。

## 结果

- `code-draft/output/{raw4,fold,psd}_{blank,small,plates}.png`：9 张单图（每组 3 张），
  **同类图共用同一比例尺**（raw4: 63.4–111.6 counts / 0–4 个周期；fold: −13.6–8.8；psd: 0–9.8 / 0.2–40 Hz）
- `code-draft/output/noise_budget.png`：三组伪影/噪声预算
- `code-draft/output/analysis.json`：处理阶段的全部结果（绘图只读它）
- `code-draft/output/cases.csv`：指标表
- 结论与表格见 [`COMPARISON.md`](COMPARISON.md)

## 结论与遗留

（对结论的定稿见 [`COMPARISON.md`](COMPARISON.md) §4–§5；本文档只保留流程与复现说明。）

## 变更记录

- 26-12-28：按已确认的 MEC 采样率 125 Hz 重算（fs/5 = 25 Hz；心率 95.3 / 109.6 / 84.2 bpm；频谱横轴扩到 0–40 Hz）。

- 26-12-20：三组对照分析落地（9 张单图 + 噪声预算 + 指标表），见 `COMPARISON.md`。
- 26-12-02：两篇参考文献入库（`raw/refs/`）并提取文本，完成采集设备对比（`docs/REFS.md`）。
- 26-12-02：建立本实验骨架（`.gitignore`、`justfile`、`code-draft/main.py` 占位、`ref/` 取数机制）。

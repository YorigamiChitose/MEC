# 26-12-15_snr 提升 MEC 信号信噪比的思路验证

## 目标

在不改动采集硬件的前提下，用软件手段评估哪些降噪/优化思路能提升 MEC 血流信号的 SNR。
（方案待定；本目录先搭好取数与运行骨架。）

## 数据

- 参考文献：`raw/refs/`（两篇 PDF，已重命名 ASCII 并设只读），
  文本提取在 `ref/papers/`（不入库），链路对比见 [`REFS.md`](REFS.md)
- 跨实验取数：`../ref/`（不入库），由 `justfile` 的 `ref` 配方重新生成
  - `ref/mec15`、`ref/mec21`、`ref/mec12`：最优段波形与指标
  - `ref/mag_small`、`ref/mag_plates`：两幅磁场分布
- 上游来源：`26-11-15`、`26-11-21`、`26-11-12`、`26-12-02`、`26-12-01`

## 方法

待定（候选方向：锁相/相位平均、正反相减、fs/5 伪影建模与陷波、差分与共模抑制、
以心率或伪影相位为参考的相干平均等，见 `26-12-02_analysis/docs/`）。

## 参数与环境

- 环境：`nix develop`（仓库根 `flake.nix`）+ uv，依赖见仓库根 `uv.lock`
- 随机性：待定（若用噪声仿真需固定种子）

## 复现

```bash
just sync
just run 26-12-15_snr      # ref（上游取数）+ 分析
just clean 26-12-15_snr    # 清理 ref/ 与 output/
```

## 结果

（待填）

## 结论与遗留

（待填）

## 变更记录

- 26-12-02：两篇参考文献入库（`raw/refs/`）并提取文本，完成采集设备对比（`docs/REFS.md`）。
- 26-12-02：建立本实验骨架（`.gitignore`、`justfile`、`code-draft/main.py` 占位、`ref/` 取数机制）。

# 26-12-02 磁铁上方竖直平面磁场 |B| 分布拟合

## 目标

把磁铁（h×w×d = 1×2×2 cm，z 为竖直方向）上方 `y = 0` 竖直平面（z0x 平面）的实测磁场模值
拟合成 0.1 cm 网格上的连续场，并出对数色标分布图，作为后续仿真/模型对照的基准。

## 数据

- 文件：`../raw/raw_data.toml`，sha256 `b487544888676ebd30e8d4cd9c8200633da4fecbcabfd37600f18b0dd5ebbc39`
- 获取：2026-12-02 实验当天采集，原始交付物为 `magnet_field.zip`
  （sha256 `1a8008928f2f184da2616740c4a886e016d84ac5482479cb2a3cc36633764b83`，已按用户确认删除，另有备份）
- 采集方式：木板手工标坐标 + 人工摆放传感器，精度较低，**仅定性使用**
- 格式：TOML
  - `[magnet]`：`height_cm = 1.0`（z）、`width_cm = 2.0`（x）、`depth_cm = 2.0`（y）
  - `[measurement]`：平面 `z0x`，量 `|B|`，单位 mT；`x_column_cm = 0..4`（5 列）, `z_row_cm = 1..9`（9 行）
  - `[data]`：`x_0`、`x_p1..x_p4` 各 9 个值，每列对应一个 x，行对应 z = 1..9
  - `[symmetry]`：磁铁关于 x = 0 对称，负半轴由镜像补齐
- 实测点：5×9 = 45 个（+x 半平面），峰值 406 mT @ (x = 0, z = 1 cm)

## 方法

1. `raw_data.toml` → 5×9 矩阵，按对称性镜像为 x = −4…4 cm 的 9×9 矩阵。
2. 在 `log10(|B|)` 空间做双三次样条（`scipy.interpolate.RectBivariateSpline`, `kx = ky = 3`, `s = 0`），
   避免跨数量级失真。
3. 重采样到 `dx = dz = 0.1 cm` 的规则网格，写 CSV。
4. 绘制 `pcolormesh`（`inferno` + `LogNorm`）+ 等值线，叠磁铁矩形，输出 PNG（300 dpi）。

## 参数与环境

- 参数：`dx = 0.1 cm`、`dz = 0.1 cm`；默认输入 `../raw/raw_data.toml`，默认输出 `output/field_fitted.{csv,png}`；
  确定性算法，无随机种子
- 环境：NixOS，仓库根 `nix develop`（或 `.envrc` + direnv 自动进入；
  `flake.nix` 提供 Python 3.13.18 + uv 0.11.21），依赖见 `../code-draft/uv.lock`
  （`numpy`、`scipy`、`matplotlib`）
- 代码状态：初步代码 `../code-draft/main.py`（入口约定 `main.py`；尚未提升为 `code-final/`）

## 复现

```bash
just sync                    # 同步唯一虚拟环境
just run 26-12-02 --plot     # 执行本目录 justfile 的 run
```

## 结果

- `../code-draft/output/field_fitted.csv`：81 × 81 网格，6562 行（含表头），列 `x_cm,z_cm,B_mT`
- `../code-draft/output/field_fitted.png`：对数色标分布图，2400×1800 px @ 300 dpi
- 峰值 406.0 mT @ (x = 0.0, z = 1.0 cm)；网格最小值 0.53 mT
- 与原始 zip 内同名产物比对：CSV 数值逐行一致（原文件为 CRLF 行尾，其余相同）；
  PNG 因 matplotlib 版本不同非位级一致，形态一致（现按仓库规则重绘为 300 dpi）

## 结论与遗留问题

- 数据为手工采样，仅定性；样条在 x = ±4 cm、z = 9 cm 边界处是插值终点，无外推能力。
- 待办（提升到 `code-final/` 时）：增加与偶极/有限元模型的定量对照；补充不确定度说明。
- 原始交付件 `requirements.txt` 已删除（依赖已由 `pyproject.toml` + `uv.lock` 完整表达，历史可在 commit 中追溯）。

## 变更记录

- 26-12-02：建立目录骨架，`magnet_field.zip` 移入 `raw/` 并设只读。
- 26-12-02：解压分类：`raw_data.toml` → `raw/`；`fit_magnet.py`、`requirements.txt` → `code-draft/`；
  `field_fitted.csv`、`field_fitted.png` 属生成物，改由代码重跑至 `code-draft/output/`；zip 删除。
  新增 `pyproject.toml` + `uv.lock`，用 `nix develop` + `uv` 复现；删除被取代的 `requirements.txt`。
- 26-12-02：复现命令收敛为 `just sync` + `just run`（`justfile` 提供统一入口）。
- 26-12-02：新增本目录 `justfile`（`run` / `clean`），顶层 `just run 26-12-02` 转发到它。
- 26-12-02：依赖清单上移到仓库根 `pyproject.toml` + `uv.lock`，全项目共用一个 `.venv`。
- 26-12-02：入口脚本改名为 `main.py`（`just run` 依赖此约定）；默认输入/输出改为 `../raw/raw_data.toml`
  与 `output/`，脚本自建输出目录；出图 dpi 由 150 改为 300。
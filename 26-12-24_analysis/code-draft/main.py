"""两种磁场条件的场分布对照图（小磁铁在左、平板磁铁在右）。

约束（用户要求）：
- 左右两幅图共用同一坐标窗口（5 x 5 cm）、同一对数颜色标尺、等比例坐标；
- 图内**不出现任何文字标注**（无标题、无知注、无图例、无等值线标签）。

统一口径：
- 横轴 x / cm 在两图中含义相同（穿过场源的横向坐标），窗口取 x ∈ [-2.5, 2.5]；
- 纵轴 d / cm 统一为"离开场源表面的距离"，向下即进入手臂，窗口取 d ∈ [0, 5]：
  * 小磁铁：d = z - 1.0（26-12-02 的场图原点在木板，磁铁本体占 z = 0-1 cm，
    上表面 z = 1 cm 即 d = 0；实测只覆盖 d ≥ 0，故不存在外插）；
  * 平板：d = 2.5 - y（y 是两板之间的坐标，上极板内表面 y = +2.5 即 d = 0，
    间隙 5 cm 正好铺满窗口）。

数值产物（`output/field_pair.csv`）保留两幅图的网格，图只读它。
"""

from __future__ import annotations

import argparse
import tomllib
import hashlib
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm, Normalize

R_ARM = 2.0          # 手臂半径 (cm)
MAGNET_HEIGHT = 1.0  # 小磁铁场图的 z 原点在木板上，磁铁占 z = 0-1 cm
PLATE_GAP = 5.0      # 两平板间距 (cm)

WIN_X = (-2.5, 2.5)  # 两图共用的横向窗口 (cm)
WIN_D = (0.0, 5.0)   # 两图共用的"离场源表面"窗口 (cm)
VMIN, VMAX = 1.0, 400.0  # 两图共用的对数色标范围 (mT)

NAME = "field_small_log1-{peak:.0f}mt_vs_plates_lin{lo:.0f}-{hi:.0f}mt_d0-5cm.png"

# 测量点（电极）在统一坐标里的位置，单位 cm；d 从场源表面往下量
ELEC_SMALL_D = 0.10   # 小磁铁的接触电极：位于峰值点（磁铁上表面中心，d = 0）下方 1 mm
ELEC_PLATES_D = 0.50  # 平板：电极贴在前臂上表面 y = +2.0 cm，即 d = 2.5 - 2.0


# ---------------------------------------------------------------- 输入
def load_grid(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """读上游 `field_fitted.csv`（列：x、y/z、B），返回 (x, y, B[y, x])。"""
    d = np.genfromtxt(path, delimiter=",", names=True)
    xn, yn, bn = d.dtype.names
    x = np.unique(d[xn])
    y = np.unique(d[yn])
    B = d[bn].reshape(len(y), len(x))
    return x, y, B


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def verify_inputs(root: Path, cfg: dict) -> list[str]:
    issues = []
    for name, item in cfg.get("upstream", {}).items():
        p = root / item["path"]
        if not p.is_file():
            issues.append(f"{name}: missing {item['path']}")
        elif sha256(p) != item["sha256"]:
            issues.append(f"{name}: sha256 changed {item['path']}")
    return issues


def bilinear(x: np.ndarray, d: np.ndarray, B: np.ndarray, x0: float, d0: float) -> float:
    """在 (x, d) 网格上做双线性插值取 |B|。"""
    xs = np.asarray(x, float)
    ds = np.asarray(d, float)
    if ds[0] > ds[-1]:
        ds, B = ds[::-1], B[::-1, :]
    i = int(np.clip(np.searchsorted(xs, x0) - 1, 0, len(xs) - 2))
    j = int(np.clip(np.searchsorted(ds, d0) - 1, 0, len(ds) - 2))
    tx = (x0 - xs[i]) / (xs[i + 1] - xs[i])
    td = (d0 - ds[j]) / (ds[j + 1] - ds[j])
    return float((1 - tx) * (1 - td) * B[j, i] + tx * (1 - td) * B[j, i + 1]
                 + (1 - tx) * td * B[j + 1, i] + tx * td * B[j + 1, i + 1])


def to_source_distance_small(x: np.ndarray, y: np.ndarray, B: np.ndarray):
    d = np.round(y - MAGNET_HEIGHT, 10)   # z -> 离磁铁上表面的距离
    return x, d, B


def to_source_distance_plates(x: np.ndarray, y: np.ndarray, B: np.ndarray):
    d = np.round(PLATE_GAP / 2 - y, 10)   # 上极板内表面 -> 往下量
    return x, d, B


# ---------------------------------------------------------------- 图
def window(panel):
    """把网格裁到两图共用的窗口，返回 (x, d, B, 窗口内场强)。"""
    x, d, B = panel
    X, D = np.meshgrid(x, d)
    keep = (X >= WIN_X[0]) & (X <= WIN_X[1]) & (D >= WIN_D[0]) & (D <= WIN_D[1])
    return x, d, B, B[keep]


def plate_levels(Bwin):
    """平板用线性色标，范围取窗口内实测值向外取整到 1 mT。"""
    return float(np.floor(Bwin.min())), float(np.ceil(Bwin.max()))


def mark_electrode(ax, xe: float, de: float, text: str) -> None:
    """在图上标出电极位置：空心圆 + 十字 + 一行小字（白字黑描边）。"""
    import matplotlib.patheffects as pe
    ax.plot(xe, de, "o", ms=10, mfc="none", mec="white", mew=1.4, zorder=5)
    ax.plot(xe, de, "+", ms=7, color="white", mew=1.1, zorder=5)
    # 靠近上边缘时把字放到标记下方，避免压到边框
    if de <= WIN_D[0] + 0.5:
        tx, td, va = xe + 0.18, de + 0.42, "top"
    else:
        tx, td, va = xe + 0.18, de, "center"
    t = ax.text(tx, td, text, color="white", fontsize=8, va=va, ha="left", zorder=6)
    t.set_path_effects([pe.withStroke(linewidth=2.2, foreground="black")])


def plot_pair(panels, path: Path, electrodes=None) -> list[float]:
    """panels = [(x, d, B), (x, d, B)]；左小磁铁（对数色标）、右平板（线性色标）。

    两图共用同一坐标窗口与同一正方形比例，但**各自独立的色标**，各自一条 colorbar。
    """
    fig = plt.figure(figsize=(8.0, 3.3), layout="constrained")
    gs = fig.add_gridspec(1, 4, width_ratios=[1, 0.055, 1, 0.055])
    ax0 = fig.add_subplot(gs[0, 0])
    cax0 = fig.add_subplot(gs[0, 1])
    ax1 = fig.add_subplot(gs[0, 2], sharey=ax0)
    cax1 = fig.add_subplot(gs[0, 3])

    peak = float(window(panels[0])[3].max())     # 窗口内最高值 = 磁铁上表面中心
    norm0 = LogNorm(vmin=VMIN, vmax=peak)         # 顶端正好压在峰值上，色标能读出最高值
    lo, hi = plate_levels(window(panels[1])[3])
    norm1 = Normalize(vmin=lo, vmax=hi)

    for k, (ax, cax, (x, d, B), norm) in enumerate(((ax0, cax0, panels[0], norm0),
                                                    (ax1, cax1, panels[1], norm1))):
        im = ax.pcolormesh(x, d, B, cmap="inferno", norm=norm, shading="auto", rasterized=True)
        ax.set_xlim(*WIN_X)
        ax.set_ylim(WIN_D[1], WIN_D[0])   # d 向下增大：远离场源的方向朝下
        ax.set_box_aspect(1.0)            # 两幅图都是 5 x 5 cm 的正方形
        ax.set_xlabel("x / cm")
        cb = fig.colorbar(im, cax=cax)
        cb.set_label("|B| / mT")
        if k == 0:  # 对数色标：用十进制刻度，并把窗口最高值本身作为一个刻度
            ticks = [t for t in (1, 2, 5, 10, 20, 50, 100, 200) if t < 0.9 * peak] + [peak]
            cb.set_ticks(ticks)
            cb.set_ticklabels([f"{t:g}" for t in ticks])
        cb.outline.set_linewidth(0.6)
        cb.ax.tick_params(labelsize=8, width=0.6, length=2.5)
        if electrodes is not None:
            xe, de, label = electrodes[k]
            mark_electrode(ax, xe, de, label)
    ax1.tick_params(labelleft=False)
    ax0.set_ylabel("distance from source / cm")

    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return [lo, hi]


def write_pair_csv(panels, path: Path) -> None:
    rows = []
    for cond, (x, d, B) in zip(("small_magnet", "two_plates"), panels):
        X, D = np.meshgrid(x, d)
        keep = (X >= WIN_X[0]) & (X <= WIN_X[1]) & (D >= WIN_D[0]) & (D <= WIN_D[1])
        rows.append((cond, X[keep], D[keep], B[keep]))
    with path.open("w") as f:
        f.write("condition,x_cm,source_distance_cm,B_mT\n")
        for cond, X, D, B in rows:
            for xi, di, bi in zip(X, D, B):
                f.write(f"{cond},{xi:.4f},{di:.4f},{bi:.4f}\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="两种磁场条件的场分布对照图")
    ap.add_argument("--ref", default=None, help="默认 ../ref")
    ap.add_argument("--out", default=None, help="默认 ../code-draft/output")
    ap.add_argument("--elec-small-d", type=float, default=ELEC_SMALL_D,
                    help=f"小磁铁电极离磁铁上表面的距离 (cm)，默认 {ELEC_SMALL_D}")
    ap.add_argument("--elec-plates-d", type=float, default=ELEC_PLATES_D,
                    help=f"平板电极离上极板内表面的距离 (cm)，默认 {ELEC_PLATES_D}")
    args = ap.parse_args()

    here = Path(__file__).resolve()
    base = here.parents[1]
    ref = Path(args.ref) if args.ref else base / "ref"
    out = Path(args.out) if args.out else here.parent / "output"
    out.mkdir(parents=True, exist_ok=True)

    cfg = tomllib.loads((base / "raw" / "inputs.toml").read_text())
    for msg in verify_inputs(here.parents[2], cfg):
        print(f"[warn] input drifted: {msg}")

    small = to_source_distance_small(*load_grid(ref / "mag_small" / "field_fitted.csv"))
    plates = to_source_distance_plates(*load_grid(ref / "mag_plates" / "field_fitted.csv"))

    peak = float(window(small)[3].max())
    lo, hi = plate_levels(window(plates)[3])
    name = NAME.format(peak=peak, lo=lo, hi=hi)
    electrodes = []
    for panel, de, label in ((small, args.elec_small_d, "electrode"),
                             (plates, args.elec_plates_d, "electrode")):
        x, d, B = panel
        b = bilinear(x, d, B, 0.0, de)
        electrodes.append((0.0, de, f"{label} {b:.0f} mT"))
        print(f"{label} @ x = 0, d = {de:.2f} cm: |B| = {b:.1f} mT")
    plot_pair([small, plates], out / name, electrodes)
    write_pair_csv([small, plates], out / "field_pair.csv")

    for cond, (x, d, B) in zip(("small magnet", "two plates"), (small, plates)):
        bw = window((x, d, B))[3]
        print(f"{cond}: window {bw.min():.1f}-{bw.max():.1f} mT, median {np.median(bw):.1f} mT")
    print(f"colour scales: small log {VMIN:.0f}-{peak:.0f} mT (peak = window max), "
          f"plates linear {lo:.0f}-{hi:.0f} mT")
    print(f"wrote {out / name}")


if __name__ == "__main__":
    main()

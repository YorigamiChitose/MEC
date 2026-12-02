"""26-12-01 平板磁铁 |B| 分布的初步拟合与出图。

流程：读 raw/plate_gap5cm.toml → 取所有扫描线的公共 x 区间 → 在 log10(|B|) 空间做
双三次样条 → 重采样到 0.1 cm 网格 → 输出 CSV 与图。

注意：y 方向只有 9 个测量节点（0.625 cm 间隔），0.1 cm 的 y 网格是纯插值，不代表分辨率；
图与文档都必须标注这一点。
"""

from __future__ import annotations

import argparse
import csv
import json
import tomllib
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from scipy.interpolate import RectBivariateSpline

DX = DZ = 0.1      # 输出网格步长 (cm)


def load(path):
    with open(path, "rb") as fh:
        cfg = tomllib.load(fh)
    grid, cols = cfg["grid"], cfg["columns"]
    x0, dx = float(grid["x_start_cm"]), float(grid["dx_cm"])
    y = np.asarray(grid["y_cm"], dtype=float)
    lines = []
    for name, vals in cols.items():
        v = np.asarray(vals, dtype=float)
        lines.append(dict(name=name, y=y[int(name[3:]) - 1], x=x0 + dx * np.arange(len(v)), b=v))
    lines.sort(key=lambda d: d["y"])
    return cfg, lines


def to_grid(lines):
    """取公共 x 区间（各列长度不同），返回 x, y, B(ny, nx)。"""
    n = min(len(d["x"]) for d in lines)
    x = lines[0]["x"][:n]
    for d in lines[1:]:
        if not np.allclose(d["x"][:n], x):
            raise SystemExit("x grids are not aligned")
    y = np.array([d["y"] for d in lines], dtype=float)
    B = np.vstack([d["b"][:n] for d in lines])
    return x, y, B


def fit(x, y, B, dx=DX, dz=DZ):
    """log10 空间双三次样条（与 26-12-02 小磁铁同一做法）。

    注意转置：RectBivariateSpline(x, y, logB.T).ev(xi, yi) 返回 (len(xi), len(yi))，
    本项目一律用 (ny, nx) 排列，返回前 .T。
    """
    spl = RectBivariateSpline(x, y, np.log10(B).T, kx=3, ky=3, s=0)
    xi = np.arange(x[0], x[-1] + 1e-9, dx)
    yi = np.arange(y[0], y[-1] + 1e-9, dz)
    Bi = np.power(10.0, spl(xi, yi)).T
    assert Bi.shape == (len(yi), len(xi))
    return xi, yi, Bi, spl


def write_csv(xi, yi, Bi, path):
    X, Z = np.meshgrid(xi, yi)          # (ny, nx)
    np.savetxt(path, np.column_stack([X.ravel(), Z.ravel(), Bi.ravel()]),
               delimiter=",", header="x_cm,y_cm,B_mT", comments="", fmt="%.4f")


def plot(x, y, B, xi, yi, Bi, cfg, path):
    gap = cfg["setup"]["gap_cm"]
    fig = plt.figure(figsize=(13.2, 8.4))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.25, 1], hspace=0.34, wspace=0.3)

    # (a) 拟合场 + 测量点
    ax = fig.add_subplot(gs[0, :2])
    norm = LogNorm(vmin=max(Bi.min(), 1e-3), vmax=Bi.max())
    cf = ax.pcolormesh(xi, yi, Bi, cmap="inferno", norm=norm, shading="auto")
    levels = np.round(np.linspace(Bi.min(), Bi.max(), 9), 1)
    cs = ax.contour(xi, yi, Bi, levels=levels, colors="white", linewidths=0.5, norm=norm)
    ax.clabel(cs, fmt="%g", fontsize=7, colors="white")
    X, Y = np.meshgrid(x, y)
    ax.plot(X.ravel(), Y.ravel(), ".", ms=1.6, color="0.75", alpha=0.5)
    for yb in (-gap / 2, gap / 2):
        ax.axhline(yb, color="white", lw=2.0)
    ax.set_xlabel("x / cm")
    ax.set_ylabel("y / cm")
    ax.set_title("(a) fitted |B| on the y0x plane (log scale); grey dots = measured samples\n"
                 "y has only 9 measurement lines -> 0.1 cm grid in y is interpolation, not resolution")
    fig.colorbar(cf, ax=ax, label="|B| (mT)")

    # (b) 沿 y 的剖面（取 x = 0 与两侧）
    ax = fig.add_subplot(gs[0, 2])
    for c, xt in zip(("C0", "C1", "C2"), (-2.0, 0.0, 2.0)):
        j = int(np.argmin(np.abs(x - xt)))
        k = int(np.argmin(np.abs(xi - xt)))
        ax.plot(y, B[:, j], "o", ms=4, mfc="none", color=c)
        ax.plot(yi, Bi[:, k], "-", lw=1.2, color=c, label=f"x = {xi[k]:+.1f} cm")
    ax.set_xlabel("y / cm (vertical, between plates)")
    ax.set_ylabel("|B| (mT)")
    ax.set_title("(b) profiles along y\ncircles = measured, lines = spline", fontsize=9)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7)

    # (c) 沿 x 的剖面
    ax = fig.add_subplot(gs[1, :])
    for c, yt in zip(("C0", "C1", "C2", "C3", "C4"), (-gap / 2, -gap / 4, 0.0, gap / 4, gap / 2)):
        i = int(np.argmin(np.abs(y - yt)))
        k = int(np.argmin(np.abs(yi - yt)))
        ax.plot(x, B[i], "o", ms=3, mfc="none", color=c)
        ax.plot(xi, Bi[k], "-", lw=1.0, color=c, label=f"y = {yi[k]:+.2f} cm")
    ax.set_xlabel("x / cm (scan direction)")
    ax.set_ylabel("|B| (mT)")
    ax.set_title("(c) profiles along x: measured (circles) vs spline (lines)", fontsize=9)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7, ncol=5)

    fig.suptitle(f"{cfg['setup']['magnet']} gap {gap} cm: |B| map", fontsize=13)
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description="平板磁铁 |B| 分布：样条拟合 + 出图")
    ap.add_argument("--data", default=None, help="默认 ../raw/plate_gap5cm.toml")
    ap.add_argument("--out", default=None, help="默认 ../code-draft/output/")
    ap.add_argument("--no-plot", action="store_true", help="只出 CSV，不画图")
    args = ap.parse_args()

    here = Path(__file__).resolve()
    data = Path(args.data) if args.data else here.parents[1] / "raw" / "plate_gap5cm.toml"
    out = Path(args.out) if args.out else here.parent / "output"
    out.mkdir(parents=True, exist_ok=True)

    cfg, lines = load(data)
    x, y, B = to_grid(lines)
    xi, yi, Bi, spl = fit(x, y, B)
    write_csv(xi, yi, Bi, out / "field_fitted.csv")

    # 样条在测量节点上的误差（应约为 0，仅作健全性检查）
    node_err = np.power(10.0, spl.ev(np.repeat(x, len(y)), np.tile(y, len(x)))) - B.T.ravel()
    # 上下对称性：y 与 -y 两条扫描线的差
    n = len(lines)
    sym = [dict(pair=f"{lines[i]['name']}/{lines[n - 1 - i]['name']}",
                y_cm=float(lines[i]["y"]),
                mean_abs_diff=float(np.mean(np.abs(lines[i]["b"][:len(x)] - lines[n - 1 - i]["b"][:len(x)]))))
           for i in range(n // 2)]
    # x 方向的缓慢倾斜（拟合成直线，记录斜率与 5 cm 跨度上的变化量）
    tilt = []
    for d in lines:
        k, c0 = np.polyfit(d["x"], d["b"], 1)
        tilt.append(dict(line=d["name"], y_cm=float(d["y"]),
                         slope_mT_per_cm=float(k),
                         delta_over_5cm_mT=float(k * 5.0)))
    with open(out / "lines.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["line", "y_cm", "n", "mean_mT", "std_mT", "min_mT", "max_mT",
                    "slope_mT_per_cm", "delta_over_5cm_mT"])
        for d, s in zip(lines, tilt):
            w.writerow([d["name"], f"{d['y']:.4f}", len(d["b"]), f"{d['b'].mean():.3f}",
                        f"{d['b'].std():.3f}", f"{d['b'].min():.3f}", f"{d['b'].max():.3f}",
                        f"{s['slope_mT_per_cm']:+.4f}", f"{s['delta_over_5cm_mT']:+.3f}"])
    iy, ix = np.unravel_index(Bi.argmax(), Bi.shape)
    summary = dict(
        n_lines=len(lines), n_x=len(x), x_min=float(x[0]), x_max=float(x[-1]),
        y_min=float(y[0]), y_max=float(y[-1]), y_step=float(np.diff(y).mean()),
        b_min=float(B.min()), b_max=float(B.max()),
        fit_min=float(Bi.min()), fit_max=float(Bi.max()),
        peak=dict(x=float(xi[ix]), y=float(yi[iy]), b=float(Bi[iy, ix])),
        node_error_max=float(np.max(np.abs(node_err))),
        symmetry=sym,
        tilt=tilt,
        grid_step=[DX, DZ],
        y_crop=f"common x range of all lines: {len(x)} of "
               f"{min(len(d['x']) for d in lines)}..{max(len(d['x']) for d in lines)} samples per line",
        note="y resolution limited to 9 measurement lines (0.625 cm); y grid is interpolation",
    )
    (out / "fit_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")

    if not args.no_plot:
        plot(x, y, B, xi, yi, Bi, cfg, out / "field_fitted.png")

    print(f"grid : {len(x)} x-samples [{x[0]:+.2f}, {x[-1]:+.2f}] cm, "
          f"{len(y)} y-lines [{y[0]:+.3f}, {y[-1]:+.3f}] cm, dy = {np.diff(y).mean():.3f} cm")
    print(f"|B|  : measured {B.min():.1f}..{B.max():.1f} mT -> fitted "
          f"{Bi.min():.1f}..{Bi.max():.1f} mT")
    print(f"peak : {Bi.max():.1f} mT at (x={summary['peak']['x']:+.1f}, y={summary['peak']['y']:+.2f}) cm")
    print(f"nodes: max |spline - data| = {summary['node_error_max']:.2e} mT (interpolating spline)")
    print("sym  : |B(y)| vs |B(-y)| mean |diff| (mT)")
    for s in summary["symmetry"]:
        print(f"       {s['pair']:>13}  y={s['y_cm']:+.3f}  {s['mean_abs_diff']:5.2f}")
    print("tilt : linear slope over x (mT/cm, delta over 5 cm)")
    for d in summary["tilt"]:
        print(f"       {d['line']:>5} y={d['y_cm']:+.3f}  {d['slope_mT_per_cm']:+.3f}  "
              f"{d['delta_over_5cm_mT']:+.2f}")
    print(f"wrote {out}/field_fitted.csv{'' if args.no_plot else ', field_fitted.png'}, fit_summary.json")


if __name__ == "__main__":
    main()
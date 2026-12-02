#!/usr/bin/env python3
"""磁铁上方竖直平面(z0x)磁场 |B| 拟合脚本。

读取 raw_data.toml 中的实测数据，在 log10(|B|) 空间做双三次样条插值，
生成指定间距（默认 0.1 cm）的拟合场，输出 CSV，并可选绘制分布图（对数色标）。
"""
import argparse
import os
import numpy as np


def load_raw(path):
    try:
        import tomllib
    except ImportError:
        import tomli as tomllib
    with open(path, "rb") as f:
        return tomllib.load(f)


def build_full_grid(cfg):
    x_pos = np.asarray(cfg["measurement"]["x_column_cm"], dtype=float)  # [0,1,2,3,4]
    z = np.asarray(cfg["measurement"]["z_row_cm"], dtype=float)         # [1..9]
    d = cfg["data"]
    B_pos = np.asarray([d["x_0"], d["x_p1"], d["x_p2"], d["x_p3"], d["x_p4"]],
                       dtype=float)  # shape (5, 9): 行=+x, 列=z

    # 对称镜像到负半轴：x = [-4,-3,-2,-1,0,1,2,3,4]
    x = np.concatenate([-x_pos[:0:-1], x_pos])
    B = np.vstack([B_pos[:0:-1], B_pos])  # shape (9, 9)
    return x, z, B


def fit_field(x, z, B, dx=0.1, dz=0.1):
    from scipy.interpolate import RectBivariateSpline
    L = np.log10(B)  # 对数空间拟合，避免跨数量级失真
    spl = RectBivariateSpline(x, z, L, kx=3, ky=3, s=0)
    xi = np.arange(x[0], x[-1] + 1e-9, dx)
    zi = np.arange(z[0], z[-1] + 1e-9, dz)
    Bi = np.power(10.0, spl(xi, zi))  # shape (len(xi), len(zi))
    return xi, zi, Bi


def write_csv(xi, zi, Bi, outpath):
    X, Z = np.meshgrid(xi, zi, indexing="xy")  # both (nz, nx)
    C = Bi.T                                    # (nz, nx) 对齐 meshgrid
    rows = np.column_stack([X.ravel(), Z.ravel(), C.ravel()])
    np.savetxt(outpath, rows, delimiter=",", header="x_cm,z_cm,B_mT",
               comments="", fmt="%.4f")


def plot_field(xi, zi, Bi, cfg, outpath):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LogNorm

    C = Bi.T  # (nz, nx)
    vmin = max(float(np.nanmin(C)), 0.5)
    vmax = float(np.nanmax(C))
    norm = LogNorm(vmin=vmin, vmax=vmax)

    fig, ax = plt.subplots(figsize=(8, 6))
    cf = ax.pcolormesh(xi, zi, C, cmap="inferno", norm=norm, shading="auto")
    levels = [1, 2, 5, 10, 20, 50, 100, 200, 400]
    cs = ax.contour(xi, zi, C, levels=levels, colors="white",
                    linewidths=0.5, norm=norm)
    ax.clabel(cs, fmt="%g", fontsize=7, colors="white")

    h = cfg["magnet"]["height_cm"]
    w = cfg["magnet"]["width_cm"]
    ax.add_patch(plt.Rectangle((-w / 2, 0), w, h, fc="0.2", ec="white",
                               lw=1, zorder=5))
    ax.text(0, h / 2, "magnet", color="white", ha="center", va="center",
            fontsize=9, zorder=6)

    ax.set_xlabel("x (cm)")
    ax.set_ylabel("z (cm)")
    ax.set_title("Fitted |B| field on z0x plane (log scale)")
    fig.colorbar(cf, ax=ax, label="|B| (mT)")
    fig.tight_layout()
    fig.savefig(outpath, dpi=300)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description="拟合磁铁上方竖直平面磁场分布")
    ap.add_argument("--data", default="../raw/raw_data.toml", help="原始数据 TOML 路径")
    ap.add_argument("--dx", type=float, default=0.1, help="x 采样间距 (cm)")
    ap.add_argument("--dz", type=float, default=0.1, help="z 采样间距 (cm)")
    ap.add_argument("--out", default=None, help="输出目录（默认本目录；analysis 实验用它指到 ref/）")
    ap.add_argument("--csv", default="output/field_fitted.csv", help="输出 CSV 路径（相对输出目录）")
    ap.add_argument("--plot", action="store_true", help="输出分布图 PNG")
    ap.add_argument("--png", default="output/field_fitted.png", help="分布图 PNG 路径（相对输出目录）")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    outdir = os.path.abspath(args.out) if args.out else here

    def resolve(p, base=None):
        return p if os.path.isabs(p) else os.path.join(base or here, p)

    data_path = resolve(args.data)
    cfg = load_raw(data_path)

    x, z, B = build_full_grid(cfg)
    xi, zi, Bi = fit_field(x, z, B, args.dx, args.dz)

    csv_path = resolve(args.csv, outdir)
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    write_csv(xi, zi, Bi, csv_path)

    nz = Bi.shape[1]
    idx = int(np.argmax(Bi))
    print(f"[OK] 网格: x={xi[0]:.2f}..{xi[-1]:.2f}cm ({len(xi)}点), "
          f"z={zi[0]:.2f}..{zi[-1]:.2f}cm ({len(zi)}点)")
    print(f"[OK] 峰值 |B| = {Bi.max():.1f} mT @ "
          f"(x={xi[idx // nz]:.1f}, z={zi[idx % nz]:.1f})")
    print(f"[OK] 已写 CSV: {csv_path}")

    if args.plot:
        png_path = resolve(args.png, outdir)
        os.makedirs(os.path.dirname(png_path), exist_ok=True)
        plot_field(xi, zi, Bi, cfg, png_path)
        print(f"[OK] 已写分布图: {png_path}")


if __name__ == "__main__":
    main()

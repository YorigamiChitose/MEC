"""汇报用图：5 张尽量干净的图（只保留坐标轴、等值线、区域框，外加小磁铁峰值一处标注）。

写入 code-draft/output/present/，配 docs/PRESENTATION.md 使用。
输入全部来自 ../ref/（由 justfile 的 ref 配方生成）。
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from scipy import signal

REF = Path(__file__).resolve().parents[1] / "ref"
OUT = Path(__file__).resolve().parent / "output" / "present"

R_ARM = 2.0        # 手臂半径 (cm)
ELECTRODE_GAP = 0.1  # 小磁铁接触电极离磁铁表面 (cm)
SKIN_GAP = 0.2     # 磁铁表面到皮肤 (cm)，小磁铁专用
MAGNET_H = 1.0     # 26-12-02 场图的 z 原点在木板，磁铁占 0–1 cm
FS = 125.0         # MEC 采样率 (Hz，已确认)

SMALL = "#c0392b"
PLATE = "#1f6fd0"


def load_field(path):
    d = np.genfromtxt(path, delimiter=",", names=True)
    x = np.unique(d[d.dtype.names[0]])
    y = np.unique(d[d.dtype.names[1]])
    B = d[d.dtype.names[2]].reshape(len(y), len(x))
    return x, y, B


def load_trace(path):
    d = np.genfromtxt(path, delimiter=",", names=True)
    return d["raw_counts"], d["processed_counts"]


def fig_signal(path):
    """图 1：两条实测波形（同起点、同长度、同纵轴），峰值点用小圆点+数值标出。"""
    raw_s, proc_s = load_trace(REF / "mec15" / "best_segment.csv")
    raw_p, proc_p = load_trace(REF / "mec21" / "best_segment.csv")
    n = min(len(proc_s), len(proc_p))            # 裁到同样长度，上下两条横轴一致
    raw_s, proc_s = raw_s[:n], proc_s[:n]
    raw_p, proc_p = raw_p[:n], proc_p[:n]
    t = np.arange(n) / FS
    lim = max(np.abs(raw_s - np.median(raw_s)).max(),
              np.abs(raw_p - np.median(raw_p)).max()) * 1.15

    fig, axes = plt.subplots(2, 1, figsize=(7.2, 4.4), sharex=True, sharey=True)
    for ax, raw, proc, c in ((axes[0], raw_s, proc_s, SMALL),
                             (axes[1], raw_p, proc_p, PLATE)):
        ax.plot(t, raw - np.median(raw), lw=0.5, color="0.75")
        ax.plot(t, proc, lw=1.6, color=c)
        # 峰峰值：标出整段波形的最大/最小点，并用双箭头量出差值
        k_hi, k_lo = int(np.argmax(proc)), int(np.argmin(proc))
        for k in (k_hi, k_lo):
            ax.plot(t[k], proc[k], "o", ms=6, mfc="none", mec="black", mew=1.2)
        xa = t[max(k_hi, k_lo)] + 0.18
        ax.annotate("", xy=(xa, proc[k_hi]), xytext=(xa, proc[k_lo]),
                    arrowprops=dict(arrowstyle="<->", color="black", lw=1.0))
        ax.text(xa + 0.10, (proc[k_hi] + proc[k_lo]) / 2, f"{np.ptp(proc):.0f}",
                color="black", fontsize=9, va="center", ha="left",
                path_effects=[pe.withStroke(linewidth=2.4, foreground="white")])
        ax.set_ylim(-lim, lim)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
    axes[1].set_xlabel("time / s")
    fig.tight_layout(h_pad=0.2)
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig_field_small(path):
    """图 2a：小磁铁的场分布（对数色标 20–400 mT）+ 等值线 + 手臂圆框。"""
    xs, ys, Bs = load_field(REF / "mag_small" / "field_fitted.csv")
    BS = Bs
    zs = ys - MAGNET_H                       # 离磁铁表面的距离
    fig, ax = plt.subplots(figsize=(5.4, 4.6))
    cf = ax.pcolormesh(xs, zs, Bs, cmap="inferno", norm=LogNorm(vmin=max(Bs.min(), 1.0),
                                                                 vmax=Bs.max()), shading="auto")
    ax.contour(xs, zs, Bs, levels=[20, 50, 100, 200], colors="white", linewidths=0.6)
    th = np.linspace(0, 2 * np.pi, 300)
    ax.plot(R_ARM * np.cos(th), SKIN_GAP + R_ARM + R_ARM * np.sin(th), color="cyan", lw=1.3)
    # 峰值标注：磁铁上表面中心 406 mT
    ax.plot(0, 0, "o", ms=7, mfc="none", mec="white", mew=1.4)
    ax.text(0.32, 0.42, f"{BS.max():.0f} mT", color="black", fontsize=9.5, ha="left", va="center",
            path_effects=[pe.withStroke(linewidth=2.6, foreground="white")])
    ax.set_xlim(xs.min(), xs.max())
    ax.set_ylim(-0.1, SKIN_GAP + 2 * R_ARM + 0.3)
    ax.set_aspect("equal")
    ax.set_xlabel("x / cm")
    ax.set_ylabel("distance above magnet / cm")
    fig.colorbar(cf, ax=ax, label="|B| (mT)")
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig_field_plates(path):
    """图 2b：平板间隙的场分布（线性色标 54–62 mT）+ 等值线 + 手臂圆框。"""
    xp, yp, Bp = load_field(REF / "mag_plates" / "field_fitted.csv")
    fig, ax = plt.subplots(figsize=(5.4, 4.8))
    cf = ax.pcolormesh(xp, yp, Bp, cmap="inferno", shading="auto")
    ax.contour(xp, yp, Bp, levels=[56, 58, 60], colors="white", linewidths=0.6)
    th = np.linspace(0, 2 * np.pi, 300)
    ax.plot(R_ARM * np.cos(th), R_ARM * np.sin(th), color="cyan", lw=1.3)
    ax.set_xlim(xp.min(), xp.max())
    ax.set_ylim(yp.min(), yp.max())
    ax.set_aspect("equal")
    ax.set_xlabel("x / cm")
    ax.set_ylabel("y / cm")
    fig.colorbar(cf, ax=ax, label="|B| (mT)")
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig_depth(path):
    """图 3：两条 |B|–深度曲线 + 血管深度区域框（交点自己会说话）。"""
    xs, ys, Bs = load_field(REF / "mag_small" / "field_fitted.csv")
    xp, yp, Bp = load_field(REF / "mag_plates" / "field_fitted.csv")
    d_s = ys - MAGNET_H - SKIN_GAP          # 皮肤以下深度
    d_p = R_ARM - np.abs(yp)                # 从手臂上表面往下
    bs = Bs[:, int(np.argmin(np.abs(xs)))]
    bp = Bp[:, int(np.argmin(np.abs(xp)))]

    keep_s = d_s >= 0
    fig, ax = plt.subplots(figsize=(6.6, 4.2))
    ax.axvspan(0.3, 1.5, color="0.88", zorder=0)
    ax.semilogy(d_s[keep_s], bs[keep_s], lw=1.8, color=SMALL, label="small magnet")
    ax.semilogy(d_p, bp, lw=1.8, color=PLATE, label="two plates")
    ax.set_xlim(0, 2.5)
    ax.set_ylim(15, 500)
    ax.set_xlabel("depth below skin / cm")
    ax.set_ylabel("|B| (mT)")
    ax.legend(frameon=False, fontsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig_spectrum(path):
    """图 4：两条**原始**波形的频谱（对数纵轴）：心搏峰与 25 Hz 锯齿同时可见。"""
    raw_s, _ = load_trace(REF / "mec15" / "best_segment.csv")
    raw_p, _ = load_trace(REF / "mec21" / "best_segment.csv")

    fig, ax = plt.subplots(figsize=(6.6, 4.2))
    for proc, c in ((raw_s, SMALL), (raw_p, PLATE)):
        f, pxx = signal.periodogram(proc - proc.mean(), fs=FS, window="hann",
                                    detrend="linear", nfft=4096)
        ax.semilogy(f, np.sqrt(pxx), lw=1.2, color=c,
                    label="small magnet" if c == SMALL else "two plates")
    ax.set_xlim(0, 30)
    ax.set_xlabel("frequency / Hz")
    ax.set_ylabel("amplitude (a.u.)")
    ax.legend(frameon=False, fontsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig_relative(path):
    """图 5：各自以"皮肤处场强"归一后的衰减（相对定量：往深处走会损失多少）。"""
    xs, ys, Bs = load_field(REF / "mag_small" / "field_fitted.csv")
    xp, yp, Bp = load_field(REF / "mag_plates" / "field_fitted.csv")
    d_s = np.round(ys - MAGNET_H - SKIN_GAP, 10)        # 小磁铁：皮肤以下深度（取整避开浮点误差）
    keep_s = d_s >= -1e-9
    bs = Bs[keep_s, int(np.argmin(np.abs(xs)))]
    d_s = np.clip(d_s[keep_s], 0.0, None)

    inside = np.abs(yp) <= R_ARM                       # 平板：只取手臂截面内
    d_p = np.round(R_ARM - np.abs(yp)[inside], 10)
    bp = Bp[inside, int(np.argmin(np.abs(xp)))]
    order = np.argsort(d_p)                            # 变成递增
    d_p, bp = d_p[order], bp[order]

    b0_s = float(np.interp(0.0, d_s, bs))
    b0_p = float(np.interp(0.0, d_p, bp))

    fig, ax = plt.subplots(figsize=(6.6, 4.2))
    ax.axvspan(0.3, 1.5, color="0.88", zorder=0)
    ax.semilogy(d_s, bs / b0_s, lw=1.8, color=SMALL, label="small magnet")
    ax.semilogy(d_p, bp / b0_p, lw=1.8, color=PLATE, label="two plates")
    ax.set_xlim(0, 2.0)
    ax.set_ylim(0.03, 1.3)
    ax.set_xlabel("depth below skin / cm")
    ax.set_ylabel("|B| / |B| at skin")
    ax.legend(frameon=False, fontsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)

    print(f"relative (normalised to skin): skin small {b0_s:.1f} mT, plates {b0_p:.1f} mT")
    for d in (0.6, 1.0, 1.5, 2.0):
        print(f"  depth {d:.1f} cm: small {np.interp(d, d_s, bs / b0_s):.3f}"
              f"  plates {np.interp(d, d_p, bp / b0_p):.3f}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fig_signal(OUT / "p1_signal.png")
    fig_field_small(OUT / "p2a_field_small.png")
    fig_field_plates(OUT / "p2b_field_plates.png")
    fig_depth(OUT / "p3_depth.png")
    fig_spectrum(OUT / "p4_spectrum.png")
    fig_relative(OUT / "p5_relative.png")
    print(f"wrote {OUT}/p1_signal.png p2a_field_small.png p2b_field_plates.png "
          f"p3_depth.png p4_spectrum.png p5_relative.png")


if __name__ == "__main__":
    main()
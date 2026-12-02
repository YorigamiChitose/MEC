"""26-12-02_analysis：量化"磁场测量空间"与"场强对待测信号的影响"（纯 2-D 分析）。

输入（由 justfile 的 `ref` 配方从各实验重新生成到 ../ref/）：
  ref/mag_small/field_fitted.csv   26-12-02 小磁铁 1×2×2 cm 的 |B| 场图（x–z 平面）
  ref/mag_plates/field_fitted.csv  26-12-01 两平板间隙 5 cm 的 |B| 场图（x–y 平面）
  ref/mec15/metrics.json, ref/mec21/metrics.json   两次 MEC 实验的指标
  ref/mec12/metrics.json           11-12（质量差，仅附录）

假设（见 docs/README.md）：
  * 只做平面（2-D）分析，磁场左右/上下对称；
  * 手臂近似为半径 r_arm 的圆/半圆（青年男性前臂 D ≈ 4 cm → r_arm = 2.0 cm 可调）；
  * 小磁铁贴皮肤，磁铁极面到皮肤 0.2 cm；场图实测 z ≥ 1 cm，0.2–1 cm 段按幂律外推；
  * 平板磁铁板面尺寸未知 → 面积/积分按"实测平面"给，必要时按单位板宽归一。
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm

R_ARM = 2.0          # 手臂半径 (cm)，青年男性前臂直径 ~4 cm
SKIN_GAP = 0.2       # 小磁铁极面到皮肤的距离 (cm)：这段里夹着接触电极
ELECTRODE_GAP = 0.1  # 接触电极在"磁铁—皮肤"间隙中间 (cm)；该处的场没有实测
PLATE_GAP = 5.0      # 两平板间距 (cm)
PLATE_W = 10.0       # 板宽 (cm, 沿 x，扫描只覆盖中央 5 cm)
PLATE_L = 20.0       # 板长 (cm, 沿手臂方向 z)
EXTRAP_MAX = 1.0     # 小磁铁场图实测起始高度 (cm)


# ---------------------------------------------------------------- 读入
def load_grid(path):
    """读 field CSV（x_cm, y_cm, B_mT）→ x, y, B(ny, nx)。"""
    d = np.genfromtxt(path, delimiter=",", names=True)
    x = np.unique(d[d.dtype.names[0]])
    y = np.unique(d[d.dtype.names[1]])
    B = d[d.dtype.names[2]].reshape(len(y), len(x))
    return x, y, B


def bilinear(x, y, B, xq, yq):
    ix = np.clip(np.searchsorted(x, xq) - 1, 0, len(x) - 2)
    iy = np.clip(np.searchsorted(y, yq) - 1, 0, len(y) - 2)
    tx = (xq - x[ix]) / (x[ix + 1] - x[ix])
    ty = (yq - y[iy]) / (y[iy + 1] - y[iy])
    return ((1 - ty) * ((1 - tx) * B[iy, ix] + tx * B[iy, ix + 1])
            + ty * ((1 - tx) * B[iy + 1, ix] + tx * B[iy + 1, ix + 1]))


def decay_exponent(x, y, B, xt=0.0, lo=1.0, hi=4.0):
    """沿 x=xt 的 |B| ∝ d^-n 拟合（小磁铁：d = z）。"""
    k = int(np.argmin(np.abs(x - xt)))
    sel = (y >= lo) & (y <= hi)
    n, c = np.polyfit(np.log(y[sel]), np.log(B[sel, k]), 1)
    return float(-n), float(np.exp(c))


# ---------------------------------------------------------------- 几何
def arm_region_small(x, y, r=R_ARM, gap=SKIN_GAP):
    """小磁铁：磁铁在手臂外面，手臂是**与皮肤相切的整圆截面**（圆心在皮肤下 r 处）。

    截面：x² + (z - (gap + r))² ≤ r²，且 z ≥ gap（皮肤以下才是组织）。
    """
    X, Y = np.meshgrid(x, y)
    return (X ** 2 + (Y - (gap + r)) ** 2 <= r ** 2) & (Y >= gap)


def arm_region_plates(x, y, r=R_ARM):
    """平板：手臂在间隙中心悬空 → 圆盘 (x² + y² ≤ r²)。"""
    X, Y = np.meshgrid(x, y)
    return X ** 2 + Y ** 2 <= r ** 2


def extend_below(x, y, B, gap=SKIN_GAP):
    """把小磁铁场图向下补到 gap（实测从 EXTRAP_MAX 开始）。

    z < 1 cm 段**不做幂律外推**：把 z = 1 cm 的值沿平面平移（clamp）作为保守下界。
    幂律在 1–4 cm 上成立（n ≈ 2.5），外推到 0.2 cm 会给出 ~20 T 的荒谬值，不能用于积分。
    """
    if gap >= y[0]:
        return x, y, B
    ynew = np.arange(gap, y[-1] + 1e-9, y[1] - y[0])
    Bnew = np.vstack([np.repeat(B[:1], (ynew < y[0]).sum(), axis=0), B])
    return x, ynew, Bnew


# ---------------------------------------------------------------- 指标
THRESHOLDS = (10, 20, 50, 100, 200)   # 绝对阈值 (mT)，两种配置用同一套便于比较
VESSEL_DEPTHS = np.arange(0.8, 2.41, 0.1)   # 血管深度候选（从皮肤往内，cm）；只有 >= 0.8 cm 有实测
VESSEL_XS = (0.0, 1.0)               # 血管横向偏离（cm）：0 = 正中，1 = 偏离 1 cm


def field_metrics(name, x, y, B, mask, thresholds=THRESHOLDS, area_ref=None, mode="small"):
    """测量空间指标：绝对阈值下的面积/覆盖、均值、场强积分、梯度。

    mask 只覆盖"有实测数据的区域"；area_ref 给覆盖率的分母（默认 = mask 面积）。
    """
    dx = x[1] - x[0]
    dy = y[1] - y[0]
    area = dx * dy
    Ba = B[mask]
    A_arm = mask.sum() * area
    A_ref = area_ref if area_ref is not None else A_arm
    out = dict(config=name, r_arm=R_ARM,
               A_measured_cm2=float(A_arm), A_ref_cm2=float(A_ref),
               B_arm_min=float(Ba.min()), B_arm_max=float(Ba.max()),
               B_arm_mean=float(Ba.mean()),
               A_arm_cm2=float(A_arm))
    for thr in thresholds:
        m = mask & (B >= thr)
        out[f"coverage_ge{thr}mT"] = float(m.sum() * area / A_ref)
        out[f"area_ge{thr}mT_cm2"] = float(m.sum() * area)
    # 从皮肤往组织内部的穿透深度：|B| 仍 >= 阈值的最大深度（cm）
    depth = {}
    kx0 = int(np.argmin(np.abs(x)))
    if mode == "small":
        zs = y - SKIN_GAP                     # 深度从皮肤算起
        prof = B[:, kx0]
    else:
        zs = np.abs(y)
        prof = B[:, kx0]
    cap = 2 * R_ARM if mode == "small" else R_ARM
    for thr in thresholds:
        ok = zs[(prof >= thr) & (zs <= cap)]
        depth[f"depth_ge{thr}mT_cm"] = float(ok.max()) if len(ok) else 0.0
    out.update(depth)

    gy, gx = np.gradient(B, dy, dx)
    g = np.hypot(gx, gy)[mask]
    out["grad_mean_mT_per_cm"] = float(g.mean())
    out["int_B_dA"] = float(Ba.sum() * area)
    out["int_B2_dA"] = float((Ba ** 2).sum() * area)
    out["mean_B2"] = float((Ba ** 2).mean())
    return out


def reach_profile(dist, profile, thresholds=THRESHOLDS):
    """沿某条一维剖面，|B| ≥ 阈值能延伸到多远（返回 dict）。"""
    out = {}
    for thr in thresholds:
        ok = dist[profile >= thr]
        out[f"reach_ge{thr}mT_cm"] = float(ok.max()) if len(ok) else 0.0
    return out


def vessel_table(xs, ys, Bs, xp, yp, Bp, ratio, p_ref):
    """血管位置扫描：同一深度下两种配置在血管处的场强，以及"若信号 ∝ B^p，需要多大的 p"。

    小磁铁：血管点 = (x_v, 皮肤深度 d)；平板：血管点 = (x_v, y = R_ARM - d)（从上表面往下量）。
    返回 (rows, crossover_cm, depth_at_p_ref)。
    """
    rows = []
    for xv in VESSEL_XS:
        for d in VESSEL_DEPTHS:
            bs = float(bilinear(xs, ys, Bs, xv, SKIN_GAP + d))
            bp = float(bilinear(xp, yp, Bp, xv, R_ARM - d))
            p_req = (float(np.log(ratio) / np.log(bp / bs))) if bp < bs else None
            rows.append(dict(x_offset_cm=xv, depth_cm=round(float(d), 2),
                             B_small_mT=round(bs, 1), B_plates_mT=round(bp, 1),
                             ratio_plates_over_small=round(bp / bs, 4),
                             required_p=round(p_req, 3) if p_req is not None else None))

    def interp_cross(xv):
        ds = np.array([r["depth_cm"] for r in rows if r["x_offset_cm"] == xv])
        diff = np.array([r["B_small_mT"] - r["B_plates_mT"] for r in rows if r["x_offset_cm"] == xv])
        idx = np.where(np.diff(np.sign(diff)) != 0)[0]
        if not len(idx):
            return None
        i = idx[0]
        return float(ds[i] + (ds[i + 1] - ds[i]) * diff[i] / (diff[i] - diff[i + 1]))

    def interp_p(xv):
        sel = [r for r in rows if r["x_offset_cm"] == xv and r["required_p"] is not None]
        if len(sel) < 2:
            return None
        ds = np.array([r["depth_cm"] for r in sel])
        ps = np.array([r["required_p"] for r in sel])
        idx = np.where(np.diff(np.sign(ps - p_ref)) != 0)[0]
        if not len(idx):
            return None
        i = idx[0]
        return float(ds[i] + (ds[i + 1] - ds[i]) * (ps[i] - p_ref) / (ps[i] - ps[i + 1]))

    return rows, interp_cross(0.0), interp_p(0.0)


def scaling_exponent(mask_a, Ba, mask_b, Bb, area, ratio):
    """解 p 使 ∫B^p dA(平板) / ∫B^p dA(小磁铁) = ratio（信号幅度比）。"""
    ps = np.arange(0.2, 6.0, 0.01)
    f = []
    for p in ps:
        ia = np.sum(Ba ** p) * area
        ib = np.sum(Bb ** p) * area
        f.append(ib / ia - ratio)
    f = np.array(f)
    idx = np.where(np.diff(np.sign(f)) != 0)[0]
    if not len(idx):
        return float("nan"), ps, f
    return float(ps[idx[0]]), ps, f


# ---------------------------------------------------------------- 图
def plot_space_small(x, y, B, path):
    """小磁铁：磁铁在手臂**外面**，接触电极夹在磁铁与皮肤之间。"""
    fig, ax = plt.subplots(figsize=(8.0, 6.6))
    cf = ax.pcolormesh(x, y, B, cmap="inferno", norm=LogNorm(vmin=max(B.min(), 1.0), vmax=B.max()),
                       shading="auto")
    for thr, ls in zip((200, 100, 50, 20), ("-", "--", "-.", ":")):
        cs = ax.contour(x, y, B, levels=[thr], colors="white", linewidths=0.9, linestyles=ls)
        ax.clabel(cs, fmt=lambda v: f"{v:.0f} mT", fontsize=7, colors="white")

    # 手臂组织：与皮肤相切的整圆截面（磁铁在圆外）
    th = np.linspace(0, 2 * np.pi, 300)
    cz = SKIN_GAP + R_ARM
    ax.plot(R_ARM * np.cos(th), cz + R_ARM * np.sin(th), color="C0", lw=1.8,
            label=f"arm cross-section, r = {R_ARM} cm (magnet stays outside)")
    ax.axhline(SKIN_GAP, color="C0", lw=1.4)
    ax.text(2.15, SKIN_GAP + 0.12, "skin surface", color="C0", fontsize=7)

    # 磁铁（在手臂外面）与 0.2 cm 间隙（电极所在）
    ax.add_patch(plt.Rectangle((-1.0, -1.0), 2.0, 1.0, fc="0.25", ec="white"))
    ax.text(0, -0.5, "magnet 1x2x2 cm\n(outside the arm)", color="white", ha="center",
            va="center", fontsize=8)
    ax.add_patch(plt.Rectangle((-4, 0.0), 8, SKIN_GAP, fc="0.35", alpha=0.45, ec="none"))
    ax.plot(0, ELECTRODE_GAP, "o", mfc="white", mec="C1", ms=7, mew=1.6)
    ax.annotate("contact electrode\nfield NOT measured here\n(>= 406 mT, lower bound)",
                (0, ELECTRODE_GAP), (-2.9, 1.15), color="C1", fontsize=7.5,
                arrowprops=dict(arrowstyle="->", color="C1", lw=0.9))

    # 实测区是磁铁另一面的空气场，按磁铁对称性当作组织内深度分布使用
    ax.annotate("measured in air on the opposite face;\nused as a symmetry proxy for tissue depth",
                (1.6, 6.6), (-3.9, 7.4), color="white", fontsize=7,
                arrowprops=dict(arrowstyle="->", color="white", lw=0.8))
    ax.plot(0, 1.0, "o", mfc="none", mec="white", ms=8)
    ax.annotate("406 mT at 1 cm", (0, 1.0), (0.55, 2.35), color="white", fontsize=8,
                arrowprops=dict(arrowstyle="->", color="white", lw=0.8))
    ax.set_xlim(x.min(), x.max())
    ax.set_ylim(-1.1, min(y.max(), cz + R_ARM + 0.8))
    ax.set_xlabel("x / cm  (across the magnet)")
    ax.set_ylabel("z / cm  (0 = magnet face, towards the arm)")
    ax.set_title("fig 1  small magnet outside the arm, electrode in the 0.2 cm gap", fontsize=10.5)
    ax.legend(fontsize=7.5, loc="upper right")
    fig.colorbar(cf, ax=ax, label="|B| (mT)")
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_space_plates(x, y, B, path):
    """平板：一张图只讲"整个间隙都是工作区，但场很弱很匀"。"""
    fig, ax = plt.subplots(figsize=(7.6, 6.4))
    cf = ax.pcolormesh(x, y, B, cmap="inferno", shading="auto")
    for thr, ls in zip((200, 100, 50, 20), ("-", "--", "-.", ":")):
        if thr < B.min() or thr > B.max():
            continue
        cs = ax.contour(x, y, B, levels=[thr], colors="white", linewidths=0.9, linestyles=ls)
        ax.clabel(cs, fmt=lambda v: f"{v:.0f} mT", fontsize=7, colors="white")
    th = np.linspace(0, 2 * np.pi, 300)
    ax.plot(R_ARM * np.cos(th), R_ARM * np.sin(th), color="C0", lw=1.8,
            label=f"arm cross-section (r = {R_ARM} cm)")
    for yb in (-PLATE_GAP / 2, PLATE_GAP / 2):
        ax.axhline(yb, color="white", lw=2.2)
        ax.text(x.min() + 0.15, yb - 0.28, "plate surface", color="white", fontsize=7)
    ax.plot(0, R_ARM, "o", mfc="white", mec="C1", ms=7, mew=1.6)
    ax.annotate("measurement electrode\nat the top skin (59.4 mT)", (0, R_ARM), (0.55, 1.05),
                color="C1", fontsize=7.5, arrowprops=dict(arrowstyle="->", color="C1", lw=0.9))
    ax.annotate(f"{B.min():.1f}-{B.max():.1f} mT\nover the whole gap", (0, 0),
                (-2.4, 1.6), color="white", fontsize=8,
                arrowprops=dict(arrowstyle="->", color="white", lw=0.8))
    ax.set_xlim(x.min(), x.max())
    ax.set_ylim(y.min() - 0.05, y.max() + 0.05)
    ax.set_xlabel("x / cm  (across the plate width; scanned centre 5 of 10 cm)")
    ax.set_ylabel("y / cm  (between the two plates)")
    ax.set_title("fig 2  two plates 5 cm apart: a weak but almost flat field", fontsize=11)
    ax.legend(fontsize=8, loc="lower left")
    fig.colorbar(cf, ax=ax, label="|B| (mT)")
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_decay_small(x, y, B, n, c, path):
    """小磁铁：一张图只讲"场强随距离掉得多快"，并明确标出哪段不是实测。"""
    k = int(np.argmin(np.abs(x)))
    meas = y >= EXTRAP_MAX
    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    ax.loglog(y[meas], B[meas, k], "o-", ms=3, lw=1.3, color="C3", label="measured (z >= 1 cm)")
    ax.loglog(y[~meas], B[~meas, k], ":", lw=1.6, color="C0",
              label="clamped lower bound (z < 1 cm, not measured)")
    fit = (y >= 1.0) & (y <= 4.0)
    ax.loglog(y[fit], c * y[fit] ** (-n), "--", lw=1.0, color="0.35",
              label=f"power-law fit over 1-4 cm: |B| ~ d^-{n:.2f}")
    for thr in (100, 50, 20):
        ok = y[B[:, k] >= thr]
        if len(ok):
            ax.axvline(ok.max(), color="0.6", lw=0.7, ls=":")
            ax.text(ok.max(), 2.0, f"{thr} mT @ {ok.max():.1f} cm", rotation=90,
                    fontsize=7, ha="right", va="bottom", color="0.35")
    ax.axvspan(y.min(), EXTRAP_MAX, color="C0", alpha=0.10)
    ax.annotate("extrapolating the power law to 0.2 cm\nwould predict ~2x10^4 mT: unphysical,\nso it is NOT used",
                (0.2, 4000), (1.5, 6000), fontsize=7, color="0.25",
                arrowprops=dict(arrowstyle="->", color="0.25", lw=0.7))
    ax.set_ylim(0.8, 2e4)
    ax.set_xlabel("distance above the magnet face / cm")
    ax.set_ylabel("|B| (mT)")
    ax.set_title("fig 3  small magnet: the field dies off within 2-4 cm", fontsize=11)
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=7.5, loc="lower left")
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_decay_plates(x, y, B, path):
    """平板：一张图只讲"间隙里几乎没有梯度"，同时标出手臂与板面位置。"""
    k = int(np.argmin(np.abs(x)))
    d = np.abs(y)
    fig, ax = plt.subplots(figsize=(8.2, 5.0))
    ax.plot(d, B[:, k], "o-", ms=3, lw=1.2, color="C1")
    ax.axvline(R_ARM, color="C0", lw=1.2, ls="--", label=f"arm surface (r = {R_ARM} cm)")
    ax.axvline(PLATE_GAP / 2, color="0.3", lw=1.0, ls=":", label="plate surface")
    ax.set_ylim(B.min() - 6, B.max() + 3)
    ax.set_xlabel("|y| / cm  (distance from the mid-plane, towards either plate)")
    ax.set_ylabel("|B| (mT)")
    ax.set_title(f"fig 4  plates: |B| varies only {B.max() - B.min():.1f} mT across the gap", fontsize=11)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_scaling(sig, ps, f, p_star, sens, path):
    fig = plt.figure(figsize=(13.4, 4.4))
    gs = fig.add_gridspec(1, 3, wspace=0.32)

    ax = fig.add_subplot(gs[0, 0])
    labels = ["signal p2p", "SNR", "fs/5 artifact"]
    small = [1.0, 1.0, 1.0]
    plate = [sig["p2p_ratio"], sig["snr_ratio"], sig["art_ratio"]]
    idx = np.arange(3)
    ax.bar(idx - 0.19, small, 0.38, label="11-15 small magnet", color="C3")
    ax.bar(idx + 0.19, plate, 0.38, label="11-21 plates", color="C1")
    for i, v in zip(idx, plate):
        ax.text(i + 0.19, v + 0.02, f"{v:.2f}", ha="center", fontsize=8)
    ax.set_xticks(idx, labels)
    ax.set_ylabel("normalised to small magnet")
    ax.set_title("(a) measured response", fontsize=10)
    ax.legend(fontsize=7.5, loc="upper right")
    ax.set_ylim(0, 1.32)
    ax.grid(alpha=0.3, axis="y")

    ax = fig.add_subplot(gs[0, 1])
    ax.plot(ps, f, lw=1.4, color="C0")
    ax.axhline(0, color="0.4", lw=0.8)
    if np.isfinite(p_star):
        ax.axvline(p_star, color="C3", ls="--", lw=1.0, label=f"p* = {p_star:.2f}")
        ax.legend(fontsize=8)
    ax.set_xlabel("exponent p in signal ∝ ∫ B^p dA")
    ax.set_ylabel("ratio(plates/small) − measured")
    ax.set_title("(b) exponent implied by the two configs", fontsize=10)
    ax.grid(alpha=0.3)

    ax = fig.add_subplot(gs[0, 2])
    names = [f"r_arm={r}" for r in sens["r"]] + [str(g) for g in sens["gap"]]
    vals = sens["p_star"]
    ax.bar(range(len(vals)), vals, color="C2")
    ax.set_xticks(range(len(vals)), names, rotation=30, fontsize=7)
    ax.set_ylabel("p*")
    ax.set_title("(c) sensitivity to geometry assumptions", fontsize=10)
    ax.grid(alpha=0.3, axis="y")

    fig.suptitle("field strength vs measured signal (two configurations only: p is indicative, not a calibration)",
                 fontsize=9.5, y=0.98)
    fig.subplots_adjust(top=0.82)
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- 入口
def verify_inputs(root, cfg):
    """核对上游原始数据的 sha256 是否与输入指针一致（防静默改数据）。"""
    import hashlib
    bad = []
    for key, spec in cfg.get("upstream", {}).items():
        path = root / spec["path"]
        if not path.exists():
            bad.append(f"{spec['path']}: missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != spec["sha256"]:
            bad.append(f"{spec['path']}: sha256 changed")
    return bad


def plot_vessel(rows, cross_cm, depth_at_p, p_star, path):
    """血管位置：两种配置在血管处的场强随深度变化，以及"需要多大指数"才能解释实测比值。"""
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 4.8), sharex=True)

    ax = axes[0]
    for xv, ls, alpha in ((0.0, "-", 1.0), (1.0, "--", 0.55)):
        sel = [r for r in rows if r["x_offset_cm"] == xv]
        d = [r["depth_cm"] for r in sel]
        ax.semilogy(d, [r["B_small_mT"] for r in sel], ls, color="C3", alpha=alpha,
                    label=f"small magnet, on axis" if xv == 0 else "small magnet, x = 1 cm")
        ax.semilogy(d, [r["B_plates_mT"] for r in sel], ls, color="C1", alpha=alpha,
                    label="plates, on axis" if xv == 0 else "plates, x = 1 cm")
    if cross_cm:
        ax.axvline(cross_cm, color="0.4", lw=0.9, ls=":")
        ax.text(cross_cm + 0.03, 300, f"they swap at\n{cross_cm:.2f} cm", fontsize=7, color="0.3")
    ax.axvspan(0.8, 2.4, color="0.85", alpha=0.35)
    ax.set_xlabel("vessel depth below the skin / cm")
    ax.set_ylabel("|B| at the vessel (mT)")
    ax.set_title("(a) field seen by a vessel at a given depth", fontsize=10)
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=7, loc="upper right")

    ax = axes[1]
    sel = [r for r in rows if r["x_offset_cm"] == 0.0 and r["required_p"] is not None]
    d = np.array([r["depth_cm"] for r in sel])
    p = np.array([r["required_p"] for r in sel])
    ax.plot(d, p, "-o", ms=3, lw=1.3, color="C0",
            label="p required to explain the measured 0.42")
    ax.axhline(p_star, color="C3", ls="--", lw=1.0, label=f"p from the section model = {p_star:.2f}")
    if depth_at_p:
        ax.axvline(depth_at_p, color="C3", ls=":", lw=1.0)
        ax.text(depth_at_p + 0.03, min(p.max(), 12) * 0.55,
                f"agreement at\n{depth_at_p:.2f} cm", fontsize=7, color="C3")
    ax.set_ylim(0, min(float(p.max()), 15))
    ax.set_xlabel("vessel depth below the skin / cm")
    ax.set_ylabel("required exponent p")
    ax.set_title("(b) which vessel depth is consistent with which scaling", fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7, loc="upper left")

    fig.suptitle("vessel position: a deep enough vessel cannot explain why the small magnet looks better",
                 fontsize=9.5, y=0.99)
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description="磁场测量空间与场强-信号关系（2-D）")
    ap.add_argument("--ref", default=None, help="默认 ../ref")
    ap.add_argument("--out", default=None, help="默认 ../code-draft/output")
    args = ap.parse_args()

    here = Path(__file__).resolve()
    ref = Path(args.ref) if args.ref else here.parents[1] / "ref"
    out = Path(args.out) if args.out else here.parent.parent / "code-draft" / "output"
    out.mkdir(parents=True, exist_ok=True)

    import tomllib
    cfg = tomllib.loads((here.parents[1] / "raw" / "inputs.toml").read_text())
    issues = verify_inputs(here.parents[2], cfg)
    for msg in issues:
        print(f"[warn] input drifted: {msg}")

    xs, ys, Bs = load_grid(ref / "mag_small" / "field_fitted.csv")
    xp, yp, Bp = load_grid(ref / "mag_plates" / "field_fitted.csv")

    # ---- 测量空间（小磁铁：向下外推到皮肤；平板：原网格）
    n_small, c_small = decay_exponent(xs, ys, Bs)
    xs2, ys2, Bs2 = extend_below(xs, ys, Bs)
    mask_s = arm_region_small(xs2, ys2)
    mask_p = arm_region_plates(xp, yp)
    area = (xs2[1] - xs2[0]) * (ys2[1] - ys2[0])

    # 小磁铁：z < 1 cm 没有实测，覆盖率只在有数据的区域上统计（分母仍是整个手臂截面）
    Xs2, Ys2 = np.meshgrid(xs2, ys2)
    mask_s_meas = mask_s & (Ys2 >= EXTRAP_MAX)
    fm_small = field_metrics("small_magnet", xs2, ys2, Bs2, mask_s_meas,
                             area_ref=mask_s.sum() * area, mode="small")
    fm_plates = field_metrics("two_plates", xp, yp, Bp, mask_p, mode="plates")
    fm_small["decay_exponent"] = n_small
    kx = int(np.argmin(np.abs(xs2)))
    fm_small.update(reach_profile(ys2, Bs2[:, int(np.argmin(np.abs(xs2)))]))
    fm_small["B_at_1cm"] = float(bilinear(xs, ys, Bs, 0.0, EXTRAP_MAX))
    fm_small["B_at_skin_clamped"] = float(bilinear(xs2, ys2, Bs2, 0.0, SKIN_GAP))
    fm_small["near_field_measured"] = False
    fm_small["coverage_normalised_by"] = "full arm cross-section; only z >= 1 cm enters the numerator"
    fm_plates["B_at_arm_surface"] = float(bilinear(xp, yp, Bp, 0.0, R_ARM))
    fm_plates["B_at_electrode"] = fm_plates["B_at_arm_surface"]        # 电极在手臂正上方皮肤
    fm_small["B_at_electrode"] = None                                  # 间隙内未测
    fm_small["B_at_electrode_lower_bound"] = fm_small["B_at_1cm"]      # 只能给下界
    kp = int(np.argmin(np.abs(xp)))
    fm_plates.update(reach_profile(np.abs(yp), Bp[:, kp]))
    fm_plates.pop("reach_ge10mT_cm", None) if False else None

    # ---- 信号
    m15 = json.load(open(ref / "mec15" / "metrics.json"))
    m21 = json.load(open(ref / "mec21" / "metrics.json"))
    sig = dict(p2p_small=m15["best_p2p"], p2p_plates=m21["best_p2p"],
               snr_small=m15["best_snr"], snr_plates=m21["best_snr"],
               art_small=m15["art_p2p"], art_plates=m21["art_p2p"],
               r_small=m15["best_r"], r_plates=m21["best_r"])
    m12 = json.load(open(ref / "mec12" / "metrics.json"))
    sig["p2p_1212"] = m12["best_p2p"]
    sig["snr_1212"] = m12["best_snr"]
    sig["art_1212"] = m12["art_p2p"]
    sig["r_1212"] = m12["best_r"]
    sig["p2p_ratio"] = sig["p2p_plates"] / sig["p2p_small"]
    sig["snr_ratio"] = sig["snr_plates"] / sig["snr_small"]
    sig["art_ratio"] = sig["art_plates"] / sig["art_small"]

    # 只用两边都有实测的区域做标定（小磁铁 z >= 1 cm），避免近场假设污染指数
    Bs_arm = Bs2[mask_s_meas]
    Bp_arm = Bp[mask_p]
    p_star, ps, f = scaling_exponent(mask_s_meas, Bs_arm, mask_p, Bp_arm, area, sig["p2p_ratio"])
    q_star, _, _ = scaling_exponent(mask_s_meas, Bs_arm, mask_p, Bp_arm, area, sig["art_ratio"])
    p_clamp, _, _ = scaling_exponent(mask_s, Bs2[mask_s], mask_p, Bp_arm, area, sig["p2p_ratio"])
    # 若只按"电极处局部场"解释：小磁铁电极场仅是下界 → 得到 p_local 的上界
    b_ratio_max = fm_plates["B_at_electrode"] / fm_small["B_at_electrode_lower_bound"]
    p_local_max = float(np.log(sig["p2p_ratio"]) / np.log(b_ratio_max))

    # ---- 血管位置
    vessel_rows, cross_cm, depth_at_p = vessel_table(xs2, ys2, Bs2, xp, yp, Bp,
                                                     sig["p2p_ratio"], p_star)
    vessel_tbl = {r["depth_cm"]: r for r in vessel_rows if r["x_offset_cm"] == 0.0}

    # ---- 敏感性：手臂半径与贴附间隙
    sens = dict(r=[], gap=[], p_star=[])
    for r in (1.8, 2.0, 2.2):
        ms = arm_region_small(xs2, ys2, r=r) & (Ys2 >= EXTRAP_MAX)
        mp = arm_region_plates(xp, yp, r=r)
        p_, _, _ = scaling_exponent(ms, Bs2[ms], mp, Bp[mp], area, sig["p2p_ratio"])
        sens["r"].append(r)
        sens["p_star"].append(p_)
    base = len(sens["p_star"])
    sens["gap"].append("near-field clamped")
    sens["p_star"].append(p_clamp)

    # ---- 落盘
    with open(out / "field_metrics.csv", "w", newline="") as fh:
        keys = sorted(set(fm_small) | set(fm_plates))
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for row in (fm_small, fm_plates):
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()})
    with open(out / "signal_metrics.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["quantity", "small_magnet_11-15", "plates_11-21", "ratio"])
        w.writerow(["template p2p (counts)", f"{sig['p2p_small']:.2f}", f"{sig['p2p_plates']:.2f}",
                    f"{sig['p2p_ratio']:.3f}"])
        w.writerow(["SNR", f"{sig['snr_small']:.2f}", f"{sig['snr_plates']:.2f}",
                    f"{sig['snr_ratio']:.3f}"])
        w.writerow(["fs/5 artifact p2p (counts)", f"{sig['art_small']:.2f}", f"{sig['art_plates']:.2f}",
                    f"{sig['art_ratio']:.3f}"])
        w.writerow(["beat r", f"{sig['r_small']:.2f}", f"{sig['r_plates']:.2f}", ""])
        w.writerow([])
        w.writerow(["appendix: 11-12 (same magnet as 11-15, poor data)", "", "", ""])
        w.writerow(["template p2p (counts)", f"{sig['p2p_small']:.2f}", f"{sig['p2p_1212']:.2f}", ""])
        w.writerow(["SNR", f"{sig['snr_small']:.2f}", f"{sig['snr_1212']:.2f}", ""])
        w.writerow(["fs/5 artifact p2p (counts)", f"{sig['art_small']:.2f}", f"{sig['art_1212']:.2f}", ""])
        w.writerow(["beat r", f"{sig['r_small']:.2f}", f"{sig['r_1212']:.2f}", ""])
    with open(out / "vessel_position.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(vessel_rows[0]))
        w.writeheader()
        w.writerows(vessel_rows)

    with open(out / "scaling.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["quantity", "value"])
        w.writerow(["p_star_signal", f"{p_star:.3f}"])
        w.writerow(["q_star_artifact", f"{q_star:.3f}"])
        for r, p_ in zip(sens["r"], sens["p_star"][:base]):
            w.writerow([f"p_star_r_arm_{r}", f"{p_:.3f}"])
        for g, p_ in zip(sens["gap"], sens["p_star"][base:]):
            w.writerow([f"p_star_{g.replace(' ', '_')}", f"{p_:.3f}"])
    summary = dict(sig=sig, p_star=p_star, q_star=q_star, sens=sens,
                   p_local_max=p_local_max,
                   vessel=dict(crossover_depth_cm=cross_cm,
                               depth_where_required_p_equals_p_star_cm=depth_at_p,
                               p_star=p_star, p2p_ratio=sig["p2p_ratio"],
                               rows=vessel_rows),
                   electrode=dict(small_lower_bound_mT=fm_small["B_at_electrode_lower_bound"],
                                  plates_mT=fm_plates["B_at_electrode"],
                                  ratio_upper_bound=b_ratio_max),
                   field=dict(small=fm_small, plates=fm_plates))
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")

    plot_space_small(xs2, ys2, Bs2, out / "fig1_space_small.png")
    plot_space_plates(xp, yp, Bp, out / "fig2_space_plates.png")
    plot_decay_small(xs2, ys2, Bs2, n_small, c_small, out / "fig3_decay_small.png")
    plot_decay_plates(xp, yp, Bp, out / "fig4_decay_plates.png")
    plot_scaling(sig, ps, f, p_star, sens, out / "fig5_scaling.png")
    plot_vessel(vessel_rows, cross_cm, depth_at_p, p_star, out / "fig6_vessel.png")

    # ---- 控制台摘要
    print(f"arm model: r = {R_ARM} cm, skin gap = {SKIN_GAP} cm, plate gap = {PLATE_GAP} cm, "
          f"plate face {PLATE_W}x{PLATE_L} cm (scan covers {xp.max() - xp.min():.1f} of {PLATE_W} cm width; 2-D only)")
    print(f"small magnet : B(1 cm) = {fm_small['B_at_1cm']:.0f} mT (z < 1 cm not measured, clamped), "
          f"decay n = {n_small:.2f}, arm-mean B = {fm_small['B_arm_mean']:.0f} mT")
    print(f"             : reach along axis >= 20/50/100 mT -> "
          f"{fm_small['reach_ge20mT_cm']:.1f}/{fm_small['reach_ge50mT_cm']:.1f}/"
          f"{fm_small['reach_ge100mT_cm']:.1f} cm; arm-area coverage >= 20/50 mT -> "
          f"{fm_small['coverage_ge20mT'] * 100:.0f}/{fm_small['coverage_ge50mT'] * 100:.0f} %")
    print(f"two plates   : B(arm surface) = {fm_plates['B_at_arm_surface']:.1f} mT, "
          f"arm-mean B = {fm_plates['B_arm_mean']:.1f} mT, "
          f"arm-area coverage >= 20/50 mT -> "
          f"{fm_plates['coverage_ge20mT'] * 100:.0f}/{fm_plates['coverage_ge50mT'] * 100:.0f} %")
    print(f"signal       : p2p {sig['p2p_small']:.1f} -> {sig['p2p_plates']:.1f} "
          f"({sig['p2p_ratio'] * 100:.0f} %), SNR {sig['snr_small']:.2f} -> {sig['snr_plates']:.2f} "
          f"({sig['snr_ratio'] * 100:.0f} %), artifact {sig['art_small']:.1f} -> {sig['art_plates']:.1f} "
          f"({sig['art_ratio'] * 100:.0f} %)")
    print(f"electrodes   : small magnet >= {fm_small['B_at_electrode_lower_bound']:.0f} mT (in the gap, unmeasured) | "
          f"plates {fm_plates['B_at_electrode']:.1f} mT (top skin) -> ratio <= {b_ratio_max:.3f}")
    print(f"penetration  : small magnet 100/50/20 mT reach depth into tissue "
          f"{fm_small['depth_ge100mT_cm']:.1f}/{fm_small['depth_ge50mT_cm']:.1f}/"
          f"{fm_small['depth_ge20mT_cm']:.1f} cm; plates >= 50 mT through the whole arm")
    print(f"vessel      : crossover depth (small = plates) {cross_cm:.2f} cm on axis; "
          f"depth that reproduces p* = {depth_at_p:.2f} cm" if cross_cm and depth_at_p else
          "vessel      : crossover not within the measured depth range")
    print(f"scaling      : p* = {p_star:.2f} (signal), q* = {q_star:.2f} (artifact), "
          f"p_local <= {p_local_max:.2f} (if only the electrode field mattered); "
          f"sensitivity p* = {[round(v, 2) for v in sens['p_star']]}")
    print(f"appendix 11-12 (same magnet, poor): p2p {sig['p2p_1212']:.1f}, "
          f"SNR {sig['snr_1212']:.2f}, artifact {sig['art_1212']:.1f} "
          f"-> same-config artifact spread {sig['art_1212']:.1f}-{sig['art_small']:.1f} counts")
    print(f"wrote {out}/{{field_metrics.csv,signal_metrics.csv,scaling.csv,summary.json,"
          f"fig1_space_small.png,fig2_space_plates.png,fig3_decay_small.png,"
          f"fig4_decay_plates.png,fig5_scaling.png,fig6_vessel.png}}")


if __name__ == "__main__":
    main()
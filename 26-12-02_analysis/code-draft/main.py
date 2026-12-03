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
ELECTRODE_GAP = 0.1  # 接触电极在"磁铁—皮肤"间隙中间 (cm)
MAGNET_HEIGHT = 1.0  # 26-12-02 场图的 z 是"木板上的高度"，磁铁本身占 0–1 cm，
                     # 所以离磁铁表面的距离 d = z - 1（整幅场图下移 1 cm 才是对的）
PLATE_GAP = 5.0      # 两平板间距 (cm)
PLATE_W = 10.0       # 板宽 (cm, 沿 x，扫描只覆盖中央 5 cm)
PLATE_L = 20.0       # 板长 (cm, 沿手臂方向 z)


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


def to_face_distance(x, y, B):
    """把 26-12-02 场图的 z（木板高度）换成"离磁铁表面的距离" d = z - MAGNET_HEIGHT。

    磁铁高 1 cm，所以实测的第一行（z = 1 cm）就是磁铁表面，d = 0。
    这样 0–0.2 cm 的电极/皮肤区间直接有实测，不再需要 clamp 或幂律外推。
    """
    assert abs(y[0] - MAGNET_HEIGHT) < 1e-9, f"unexpected map origin z = {y[0]}"
    return x, y - MAGNET_HEIGHT, B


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


def shape_aspects(name, x, y, B, mask, depth):
    """均匀性、加权采样深度、位置容错——"分布"对信号影响的几个侧面。"""
    dx = x[1] - x[0]
    dy = y[1] - y[0]
    Bm = B[mask]
    gy, gx = np.gradient(B, dy, dx)
    g = np.hypot(gx, gy)[mask]
    out = dict(config=name,
               cv_percent=float(Bm.std() / Bm.mean() * 100),
               mean_mT=float(Bm.mean()),
               grad_mean_mT_per_cm=float(g.mean()))
    for p in (1, 2, 3):
        w = Bm ** p
        out[f"centroid_depth_p{p}_cm"] = float((w * depth[mask]).sum() / w.sum())
    for sigma in (0.2, 0.5):
        out[f"tolerance_sigma{int(sigma * 10)}mm_percent"] = float(g.mean() * sigma / Bm.mean() * 100)
    return out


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
    """小磁铁：磁铁占 z = 0–1 cm，场图从它的上表面开始，接触电极在 1.0–1.2 cm 的缝里。"""
    fig, ax = plt.subplots(figsize=(8.0, 6.6))
    # y 是"离磁铁表面的距离"，画图时换回"木板上方高度" z = d + MAGNET_HEIGHT
    z = y + MAGNET_HEIGHT
    cf = ax.pcolormesh(x, z, B, cmap="inferno", norm=LogNorm(vmin=max(B.min(), 1.0), vmax=B.max()),
                       shading="auto")
    for thr, ls in zip((200, 100, 50, 20), ("-", "--", "-.", ":")):
        cs = ax.contour(x, z, B, levels=[thr], colors="white", linewidths=0.9, linestyles=ls)
        ax.clabel(cs, fmt=lambda v: f"{v:.0f} mT", fontsize=7, colors="white")

    # 手臂：皮肤在 z = 1.2 cm，整圆截面与皮肤相切（磁铁在圆外）
    skin = MAGNET_HEIGHT + SKIN_GAP
    cz = skin + R_ARM
    th = np.linspace(0, 2 * np.pi, 300)
    ax.plot(R_ARM * np.cos(th), cz + R_ARM * np.sin(th), color="C0", lw=1.8,
            label=f"arm cross-section, r = {R_ARM} cm (magnet stays outside)")
    ax.axhline(skin, color="C0", lw=1.4)
    ax.text(2.15, skin + 0.12, "skin surface", color="C0", fontsize=7)

    # 磁铁本体：z = 0–1 cm
    ax.add_patch(plt.Rectangle((-1.0, 0.0), 2.0, MAGNET_HEIGHT, fc="0.25", ec="white"))
    ax.text(0, MAGNET_HEIGHT / 2, "magnet 1x2x2 cm\n(outside the arm)",
            color="white", ha="center", va="center", fontsize=8)

    # 0.2 cm 缝隙与接触电极（z = 1.0–1.2 cm）
    ax.add_patch(plt.Rectangle((-4, MAGNET_HEIGHT), 8, SKIN_GAP, fc="0.35", alpha=0.45, ec="none"))
    z_el = MAGNET_HEIGHT + ELECTRODE_GAP
    b_el = float(bilinear(x, y, B, 0.0, ELECTRODE_GAP))
    ax.plot(0, z_el, "o", mfc="white", mec="C1", ms=7, mew=1.6)
    ax.annotate(f"contact electrode\n{b_el:.0f} mT at {z_el:.1f} cm\n(interpolated between rows)",
                (0, z_el), (-3.05, 2.05), color="C1", fontsize=7.5,
                arrowprops=dict(arrowstyle="->", color="C1", lw=0.9))

    ax.annotate("measured in air on the opposite face;\nused as a symmetry proxy for tissue depth",
                (1.6, MAGNET_HEIGHT + 6.6), (-3.9, MAGNET_HEIGHT + 7.4), color="white", fontsize=7,
                arrowprops=dict(arrowstyle="->", color="white", lw=0.8))
    ax.plot(0, MAGNET_HEIGHT, "o", mfc="none", mec="white", ms=8)
    ax.annotate("406 mT at the magnet face (z = 1 cm)", (0, MAGNET_HEIGHT), (0.55, MAGNET_HEIGHT + 1.5),
                color="white", fontsize=8, arrowprops=dict(arrowstyle="->", color="white", lw=0.8))

    ax.set_xlim(x.min(), x.max())
    ax.set_ylim(-0.2, min(z.max(), cz + R_ARM + 0.8))
    ax.set_xlabel("x / cm  (across the magnet)")
    ax.set_ylabel("z / cm  above the board  (magnet occupies 0-1 cm)")
    ax.set_title("fig 1  small magnet (z = 0-1 cm) outside the arm, electrode in the gap", fontsize=10)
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
    meas = np.ones_like(y, dtype=bool)
    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    ax.loglog(y[meas], B[meas, k], "o-", ms=3, lw=1.3, color="C3", label="measured (z >= 1 cm)")
    fit = (y >= 0.3) & (y <= 3.0)
    ax.loglog(y[fit], c * y[fit] ** (-n), "--", lw=1.0, color="0.35",
              label=f"power-law fit over 0.3-3 cm: |B| ~ d^-{n:.2f}")
    for thr in (100, 50, 20):
        ok = y[B[:, k] >= thr]
        if len(ok):
            ax.axvline(ok.max(), color="0.6", lw=0.7, ls=":")
            ax.text(ok.max(), 2.0, f"{thr} mT @ {ok.max():.1f} cm", rotation=90,
                    fontsize=7, ha="right", va="bottom", color="0.35")
    ax.annotate("map origin = magnet face,\nso d = 0 is the measured first row",
                (0.05, 380), (0.6, 900), fontsize=7, color="0.25",
                arrowprops=dict(arrowstyle="->", color="0.25", lw=0.7))
    ax.set_ylim(0.8, 1.2e3)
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
    names = [f"r_arm={r}" for r in sens["r"]] + ["row-hold d<1"]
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

    # ---- 测量空间（小磁铁：场图整体下移 1 cm，d = z - 1 为离表面距离）
    xs2, ys2, Bs2 = to_face_distance(xs, ys, Bs)
    n_small, c_small = decay_exponent(xs2, ys2, Bs2, xt=0.0, lo=0.3, hi=3.0)
    mask_s = arm_region_small(xs2, ys2)
    mask_p = arm_region_plates(xp, yp)
    area = (xs2[1] - xs2[0]) * (ys2[1] - ys2[0])

    fm_small = field_metrics("small_magnet", xs2, ys2, Bs2, mask_s, mode="small")
    fm_plates = field_metrics("two_plates", xp, yp, Bp, mask_p, mode="plates")
    fm_small["decay_exponent"] = n_small
    fm_small.update(reach_profile(ys2, Bs2[:, int(np.argmin(np.abs(xs2)))]))
    fm_small["B_at_face"] = float(bilinear(xs2, ys2, Bs2, 0.0, 0.0))
    fm_small["B_at_skin"] = float(bilinear(xs2, ys2, Bs2, 0.0, SKIN_GAP))
    fm_plates["B_at_arm_surface"] = float(bilinear(xp, yp, Bp, 0.0, R_ARM))
    fm_plates["B_at_electrode"] = fm_plates["B_at_arm_surface"]        # 电极在手臂正上方皮肤
    fm_small["B_at_electrode"] = float(bilinear(xs2, ys2, Bs2, 0.0, ELECTRODE_GAP))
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

    # 两边都覆盖整个手臂截面（小磁铁场图下移后 0–0.2 cm 也有实测），直接积分
    Bs_arm = Bs2[mask_s]
    Bp_arm = Bp[mask_p]
    p_star, ps, f = scaling_exponent(mask_s, Bs_arm, mask_p, Bp_arm, area, sig["p2p_ratio"])
    q_star, _, _ = scaling_exponent(mask_s, Bs_arm, mask_p, Bp_arm, area, sig["art_ratio"])
    # 若只按"电极处局部场"解释（现在两边都实测）
    b_ratio = fm_plates["B_at_electrode"] / fm_small["B_at_electrode"]
    p_local = float(np.log(sig["p2p_ratio"]) / np.log(b_ratio))

    # ---- 分布形态的侧面指标（均匀性 / 采样深度 / 位置容错）
    depth_s = np.meshgrid(xs2, ys2)[1] - SKIN_GAP          # 皮肤以下深度
    depth_p = R_ARM - np.meshgrid(xp, yp)[1]               # 从上表面往下
    asp_s = shape_aspects("small_magnet", xs2, ys2, Bs2, mask_s, depth_s)
    asp_p = shape_aspects("two_plates", xp, yp, Bp, mask_p, depth_p)
    with open(out / "aspects.csv", "w", newline="") as fh:
        keys = sorted(set(asp_s) | set(asp_p))
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for row in (asp_s, asp_p):
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()})

    # ---- 血管位置
    vessel_rows, cross_cm, depth_at_p = vessel_table(xs2, ys2, Bs2, xp, yp, Bp,
                                                     sig["p2p_ratio"], p_star)
    vessel_tbl = {r["depth_cm"]: r for r in vessel_rows if r["x_offset_cm"] == 0.0}

    # ---- 敏感性：手臂半径、以及"首行以下用行保持（不信任插值）"
    row = Bs2[int(np.argmin(np.abs(ys2 - 1.0)))]
    Bs_ns = Bs2.copy()
    below = ys2 < 1.0
    for j in range(Bs_ns.shape[1]):
        Bs_ns[below, j] = row[j]
    p_ns, _, _ = scaling_exponent(mask_s, Bs_ns[mask_s], mask_p, Bp_arm, area, sig["p2p_ratio"])

    # ---- 敏感性：手臂半径
    sens = dict(r=[], gap=[], p_star=[])
    for r in (1.8, 2.0, 2.2):
        ms = arm_region_small(xs2, ys2, r=r)
        mp = arm_region_plates(xp, yp, r=r)
        p_, _, _ = scaling_exponent(ms, Bs2[ms], mp, Bp[mp], area, sig["p2p_ratio"])
        sens["r"].append(r)
        sens["p_star"].append(p_)
    base = len(sens["p_star"])
    sens["gap"].append("row-hold d<1 cm")
    sens["p_star"].append(p_ns)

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
                   p_local=p_local,
                   vessel=dict(crossover_depth_cm=cross_cm,
                               depth_where_required_p_equals_p_star_cm=depth_at_p,
                               p_star=p_star, p2p_ratio=sig["p2p_ratio"],
                               rows=vessel_rows),
                   electrode=dict(small_mT=fm_small["B_at_electrode"],
                                  plates_mT=fm_plates["B_at_electrode"],
                                  ratio=b_ratio),
                   field=dict(small=fm_small, plates=fm_plates),
                   shape=dict(small=asp_s, plates=asp_p))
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
    print(f"small magnet : B(face) = {fm_small['B_at_face']:.0f} mT, B(skin, 0.2 cm) = "
          f"{fm_small['B_at_skin']:.0f} mT, decay n = {n_small:.2f} (0.3-3 cm), "
          f"arm-mean B = {fm_small['B_arm_mean']:.0f} mT")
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
    print(f"electrodes   : small magnet {fm_small['B_at_electrode']:.0f} mT (in the 0.2 cm gap) | "
          f"plates {fm_plates['B_at_electrode']:.1f} mT (top skin) -> ratio {b_ratio:.3f}")
    print(f"penetration  : small magnet 100/50/20 mT reach depth into tissue "
          f"{fm_small['depth_ge100mT_cm']:.1f}/{fm_small['depth_ge50mT_cm']:.1f}/"
          f"{fm_small['depth_ge20mT_cm']:.1f} cm; plates >= 50 mT through the whole arm")
    print(f"shape        : CV {asp_s['cv_percent']:.0f} % vs {asp_p['cv_percent']:.1f} %; "
          f"sampling depth (B^2 weighted) {asp_s['centroid_depth_p2_cm']:.2f} vs "
          f"{asp_p['centroid_depth_p2_cm']:.2f} cm; position tolerance at 2 mm "
          f"{asp_s['tolerance_sigma2mm_percent']:.0f} % vs {asp_p['tolerance_sigma2mm_percent']:.1f} %")
    print(f"vessel      : crossover depth (small = plates) {cross_cm:.2f} cm on axis; "
          f"depth that reproduces p* = {depth_at_p:.2f} cm" if cross_cm and depth_at_p else
          "vessel      : crossover not within the measured depth range")
    print(f"scaling      : p* = {p_star:.2f} (signal), q* = {q_star:.2f} (artifact), "
          f"p_local = {p_local:.2f} (if only the electrode field mattered); "
          f"sensitivity p* = {[round(v, 2) for v in sens['p_star']]}")
    print(f"appendix 11-12 (same magnet, poor): p2p {sig['p2p_1212']:.1f}, "
          f"SNR {sig['snr_1212']:.2f}, artifact {sig['art_1212']:.1f} "
          f"-> same-config artifact spread {sig['art_1212']:.1f}-{sig['art_small']:.1f} counts")
    print(f"wrote {out}/{{field_metrics.csv,signal_metrics.csv,scaling.csv,summary.json,"
          f"fig1_space_small.png,fig2_space_plates.png,fig3_decay_small.png,"
          f"fig4_decay_plates.png,fig5_scaling.png,fig6_vessel.png}} + aspects.csv")


if __name__ == "__main__":
    main()
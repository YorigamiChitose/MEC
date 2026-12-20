"""三组对照分析：空白（无磁场）/ 小磁铁 / 平板磁铁。

对每组"最好的信号段"输出三张单独图：
  1) 4 个周期的原始信号      2) 归一到 1 个周期（相位模板）      3) 频域
并给出周期、峰谷差、电极附近场强、SNR（按"搏动即血流信号"的假设）、以及伪影/噪声分解。

输入：../ref/（justfile 的 ref 配方生成）
  mec20=26-12-20 空白、mec15=26-11-15 小磁铁、mec21=26-11-21 平板
  mag_small / mag_plates = 两次磁场分布（用于电极处场强）
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "common" / "code" / "mec_ecg"))
import mec_ecg as E  # noqa: E402

REF = Path(__file__).resolve().parents[1] / "ref"
OUT = Path(__file__).resolve().parent / "output"
FS = 75.0          # 假设采样率（未实测）
R_ARM = 2.0
SKIN_GAP = 0.2
MAGNET_H = 1.0
ELECTRODE_GAP = 0.1

CASES = [
    dict(key="blank",  dir="mec20", label="no field (blank)", color="#555555"),
    dict(key="small",  dir="mec15", label="small magnet",     color="#c0392b"),
    dict(key="plates", dir="mec21", label="two plates",       color="#1f6fd0"),
]


# ---------------------------------------------------------------- 工具
def load_segment(day):
    d = np.genfromtxt(REF / day / "best_segment.csv", delimiter=",", names=True)
    return d["raw_counts"].astype(float), d["processed_counts"].astype(float)


def field_at_electrode(case):
    """电极处 / 皮肤处 / 1 cm 深处的场强（mT）。空白恒为 0。"""
    if case["key"] == "blank":
        return dict(B_electrode=0.0, B_skin=0.0, B_1cm=0.0)
    if case["key"] == "small":
        d = np.genfromtxt(REF / "mag_small" / "field_fitted.csv", delimiter=",", names=True)
        X, Z = np.unique(d["x_cm"]), np.unique(d["z_cm"] - MAGNET_H)
        grid = d["B_mT"].reshape(len(Z), len(X))

        def pick(zz):
            i = int(np.argmin(np.abs(Z - zz)))
            j = int(np.argmin(np.abs(X)))
            return float(grid[i, j])

        return dict(B_electrode=pick(ELECTRODE_GAP), B_skin=pick(SKIN_GAP), B_1cm=pick(1.0))
    d = np.genfromtxt(REF / "mag_plates" / "field_fitted.csv", delimiter=",", names=True)
    X, Y = np.unique(d["x_cm"]), np.unique(d["y_cm"])
    grid = d["B_mT"].reshape(len(Y), len(X))
    i, j = int(np.argmin(np.abs(Y - R_ARM))), int(np.argmin(np.abs(X)))
    b = float(grid[i, j])
    return dict(B_electrode=b, B_skin=b, B_1cm=b)      # 平板场内近似均匀


def analyse(case):
    raw, proc = load_segment(case["dir"])
    p, r2 = E.fundamental_period(proc)
    pairs = E.onset_pairs(proc)
    segs = [np.interp(np.linspace(0, 1, 100), np.linspace(0, 1, v - u), proc[u:v]) for u, v in pairs]
    M = np.array(segs)
    tm = np.median(M, axis=0)
    r = np.median([np.corrcoef(m, tm)[0, 1] for m in M])
    resid = (M - tm).ravel()

    pat = E.patq(raw)                       # fs/5 伪影模式
    _, bad = E.despike(raw)                 # 单点离群
    t = np.arange(len(raw))
    drift = np.polyval(np.polyfit(t, raw, 1), t)
    f, pxx = signal.periodogram(raw - raw.mean(), fs=FS, window="hann", nfft=4096)
    band = (f > 0.2) & (f < 25)
    pk = f[band][np.argmax(pxx[band])]
    art15 = float(np.sqrt(pxx[np.argmin(np.abs(f - 15.0))]))
    span = pairs[0][0], pairs[min(3, len(pairs) - 1)][1]

    return dict(
        key=case["key"], label=case["label"], color=case["color"],
        raw=raw, proc=proc, p=p, r2=r2, pairs=pairs, M=M, tm=tm, span=span,
        beats=len(pairs), r=float(r),
        p2p_template=float(np.ptp(tm)),
        p2p_raw4=float(np.ptp(raw[span[0]:span[1]])),
        p2p_proc4=float(np.ptp(proc[span[0]:span[1]])),
        period_s=float(p / FS), hr_bpm=float(60 * FS / p),
        snr=float(tm.std() / (resid.std() + 1e-9)),
        noise_floor=float(resid.std()),
        art5_p2p=float(np.ptp(pat)),
        spikes_pct=float(np.mean(bad) * 100),
        drift_std=float(drift.std()),
        spec_peak_hz=float(pk), spec_15hz=float(art15),
        **field_at_electrode(case),
    )


# ---------------------------------------------------------------- 图 1：4 周期原始信号
def fig_raw4(a, lim):
    s, e = a["span"]
    t = (np.arange(s, e) - s) / FS
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    ax.plot(t, a["raw"][s:e], lw=0.9, color=a["color"])
    for u, v in a["pairs"]:
        if s <= u < e:
            ax.axvline((u - s) / FS, color="0.6", lw=0.7, ls=":")
    ax.set_xlim(0, lim["raw_x"])
    ax.set_ylim(lim["raw_y"])
    ax.set_xlabel("time / s  (fs = 75 Hz assumed)")
    ax.set_ylabel("ADC counts (raw)")
    ax.set_title(f"{a['label']}: 4 cycles of the raw signal", fontsize=10)
    ax.grid(alpha=0.3)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / f"raw4_{a['key']}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- 图 2：归一到 1 周期
def fig_fold(a, lim):
    ph = np.linspace(0, 100, 100)
    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    for m in a["M"]:
        ax.plot(ph, m, lw=0.7, color="0.75")
    ax.plot(ph, a["tm"], lw=2.2, color=a["color"], label="median beat")
    ax.set_ylim(lim["fold_y"])
    ax.set_xlabel("cardiac phase / %")
    ax.set_ylabel("counts (processed)")
    ax.set_title(f"{a['label']}: folded to one cycle (n = {a['beats']})", fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=8)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / f"fold_{a['key']}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- 图 3：频域
def fig_psd(a, lim):
    f, pxx = signal.periodogram(a["raw"] - a["raw"].mean(), fs=FS, window="hann", nfft=4096)
    band = (f > 0.2) & (f <= 22)
    fig, ax = plt.subplots(figsize=(7.4, 3.8))
    ax.semilogx(f[band], np.sqrt(pxx[band]), lw=0.9, color=a["color"])
    ax.axvline(15.0, color="0.4", lw=0.8, ls="--")
    ax.text(15.4, ax.get_ylim()[1] * 0.55, "15 Hz (fs/5)", fontsize=7.5, color="0.35")
    ax.set_xlim(lim["psd_x"][0], lim["psd_x"][1])
    ax.set_ylim(0, lim["psd_y"])
    ax.set_xlabel("frequency / Hz")
    ax.set_ylabel("amplitude (a.u.)")
    ax.set_title(f"{a['label']}: spectrum of the raw signal", fontsize=10)
    ax.grid(alpha=0.3, which="both")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / f"psd_{a['key']}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- 图 4：噪声成分汇总
def fig_noise(rows):
    keys = [("art5_p2p", "fs/5 artifact p2p"), ("noise_floor", "residual std"),
            ("drift_std", "baseline drift std")]
    labels = [r["label"].split(" (")[0] for r in rows]
    x = np.arange(len(rows))
    w = 0.26
    fig, ax = plt.subplots(figsize=(7.6, 3.8))
    for i, (k, name) in enumerate(keys):
        vals = [r[k] for r in rows]
        ax.bar(x + (i - 1) * w, vals, w, label=name)
        for xi, v in zip(x + (i - 1) * w, vals):
            ax.text(xi, v + max(vals) * 0.02, f"{v:.1f}", ha="center", fontsize=7)
    ax.set_xticks(x, labels)
    ax.set_ylabel("counts")
    ax.set_title("artifact / noise budget across the three cases", fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    ax.grid(alpha=0.3, axis="y")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "noise_budget.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def shared_limits(rows):
    """三组共用同一比例尺：纵轴取所有组的并集范围，横轴取最长者。"""
    raw_lo = min(float(np.min(a["raw"][a["span"][0]:a["span"][1]])) for a in rows)
    raw_hi = max(float(np.max(a["raw"][a["span"][0]:a["span"][1]])) for a in rows)
    pad = 0.06 * (raw_hi - raw_lo)
    fold_lo = min(float(np.min(a["tm"])) for a in rows)
    fold_hi = max(float(np.max(a["tm"])) for a in rows)
    fpad = 0.10 * (fold_hi - fold_lo)
    psd_hi = 0.0
    for a in rows:
        f, pxx = signal.periodogram(a["raw"] - a["raw"].mean(), fs=FS, window="hann", nfft=4096)
        sel = (f > 0.2) & (f <= 22)
        psd_hi = max(psd_hi, float(np.sqrt(pxx[sel]).max()))
    return dict(
        raw_x=max((a["span"][1] - a["span"][0]) / FS for a in rows),
        raw_y=(raw_lo - pad, raw_hi + pad),
        fold_y=(fold_lo - fpad, fold_hi + fpad),
        psd_x=(0.2, 22.0), psd_y=psd_hi * 1.05,
    )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [analyse(case) for case in CASES]
    lim = shared_limits(rows)
    for a in rows:
        fig_raw4(a, lim)
        fig_fold(a, lim)
        fig_psd(a, lim)
    fig_noise(rows)

    cols = ["key", "label", "beats", "p", "period_s", "hr_bpm", "p2p_template", "p2p_raw4",
            "p2p_proc4", "r", "snr", "noise_floor", "art5_p2p", "spikes_pct", "drift_std",
            "spec_peak_hz", "spec_15hz", "B_electrode", "B_skin", "B_1cm"]
    with open(OUT / "cases.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
    (OUT / "summary.json").write_text(
        json.dumps([{k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()
                     if k in cols} for r in rows], indent=1, ensure_ascii=False) + "\n")

    print(f"{'case':<8}{'p':>7}{'HR':>7}{'tmpl p2p':>10}{'raw4 p2p':>10}{'r':>6}{'SNR':>7}"
          f"{'art5':>7}{'spk%':>7}{'drift':>7}{'B_el':>8}")
    for r in rows:
        print(f"{r['key']:<8}{r['p']:>7.1f}{r['hr_bpm']:>7.1f}{r['p2p_template']:>10.1f}"
              f"{r['p2p_raw4']:>10.1f}{r['r']:>6.2f}{r['snr']:>7.2f}{r['art5_p2p']:>7.1f}"
              f"{r['spikes_pct']:>7.2f}{r['drift_std']:>7.1f}{r['B_electrode']:>8.1f}")
    print(f"wrote {OUT}/ (9 case figures + noise_budget.png + cases.csv)")


if __name__ == "__main__":
    main()
"""UF-MEC 前臂血流实验：最简处理流程。

压缩自原始分析脚本（analysis15/a21、a32，analysis21/b18-b21），只保留主链：

    去尖峰 → 去 fs/5 伪影 → 滑动平均 + 低通 → 多谐波定基频
    → 折叠/互相关集成 → 指标与两张图

数据：每份 .mat 含变量 p，1×750 uint8（8-bit ADC 码，非 µV），无时间戳；
采样率按心动周期反推为 FS ≈ 75 Hz。

基频用"同阶数多谐波拟合"判定（而非 DFT 主峰）：21 号的二次谐波与基频能量相当，
直接取 DFT 主峰会误判成半周期（见 docs/README.md）。
"""

from __future__ import annotations

import csv
import glob
import json
from pathlib import Path

import numpy as np
import scipy.io as sio
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import signal

FS = 75.0                  # Hz，由心动周期反推
NPTS = 160                 # 折叠/集成的相位分辨率
NQ = 5                     # fs/5 伪影周期（采样点）
P_RANGE = (50.0, 100.0)    # 基频搜索范围（采样点）；上限排除 >90 bpm 的机械干扰
PEAK_DIST = 55             # 心搏起点最小间隔（采样点），沿用原始脚本
PEAK_MIN, PEAK_MAX = 55, 110   # 相邻搏动间隔的合理范围（≈41–82 bpm @ fs 75 Hz）
NBEAT = 5                  # 展示用连续搏动数


# ---------------------------------------------------------------- 预处理
def load(path):
    return sio.loadmat(str(path))["p"].ravel().astype(float)


def is_ramp(x):
    """导出 bug 的文件内容是 1,2,3,...,750 的序号斜坡。"""
    return bool(np.all(np.diff(x) == 1))


def despike(x, k=12.0):
    """medfilt5 + MAD 阈值去除单点离群。"""
    m = signal.medfilt(x, 5)
    r = x - m
    mad = np.median(np.abs(r - np.median(r))) * 1.4826
    bad = np.abs(r - np.median(r)) > max(k * mad, 10)
    y = x.copy()
    y[bad] = m[bad]
    return y, bad


def patq(x, q=NQ):
    """估计周期为 q 的加性伪影模式（q 个相位取中位）。"""
    sm = np.convolve(x - x.mean(), np.ones(q) / q, mode="same")
    r = x - x.mean() - sm
    p = np.array([np.median(r[m::q][2:-2]) for m in range(q)])
    return p - p.mean()


def proc(x):
    """四步预处理：去尖峰 → 去 fs/5 伪影 → 5 点滑动平均 → 2 阶低通。"""
    y, bad = despike(x)
    pat = patq(y)
    idx = np.arange(len(y))
    z = np.convolve(y - y.mean() - pat[idx % NQ], np.ones(NQ) / NQ, mode="same")
    b, a = signal.butter(2, 0.10, btype="low", fs=1.0)
    return signal.filtfilt(b, a, z), bad, pat


# ---------------------------------------------------------------- 周期
def harmonic_r2(y, p, nharm=3):
    """用 1..nharm 阶谐波拟合，返回解释方差比例（阶数固定，比较才公平）。"""
    t = np.arange(len(y))
    z = y - np.polyval(np.polyfit(t, y, 1), t)
    z = z - z.mean()
    basis = np.column_stack([np.exp(2j * np.pi * k * t / p) for k in range(1, nharm + 1)])
    coef, *_ = np.linalg.lstsq(basis, z, rcond=None)
    fit = (basis @ coef).real
    return float(1 - np.var(z - fit) / np.var(z))


def fundamental_period(y, prange=P_RANGE):
    """多谐波拟合扫描，返回 (基频周期, 解释方差)。"""
    ps = np.arange(prange[0], prange[1], 0.02)
    ev = np.array([harmonic_r2(y, p) for p in ps])
    k = int(np.argmax(ev))
    return float(ps[k]), float(ev[k])


def amp_at(y, p):
    """给定周期处的 DFT 幅值（counts）。"""
    t = np.arange(len(y))
    z = y - np.polyval(np.polyfit(t, y, 1), t)
    z = z - z.mean()
    return float(abs(z @ np.exp(-2j * np.pi * t / p)) * 2 / len(z))


# ---------------------------------------------------------------- 折叠与集成
def resample_segment(seg, npts=NPTS):
    return np.interp(np.linspace(0, 1, npts), np.linspace(0, 1, len(seg)), seg)


def onset_pairs(z):
    """以谷点为心搏起点，返回相邻谷对 (u, v)，间隔限制在 PEAK_MIN..PEAK_MAX。"""
    tr, _ = signal.find_peaks(-z, distance=PEAK_DIST, prominence=0.35 * np.std(z))
    return [(u, v) for u, v in zip(tr[:-1], tr[1:]) if PEAK_MIN < v - u < PEAK_MAX]


def ensemble(segs, npts=NPTS):
    """互相关对齐 + 相位归一化，返回 (逐搏矩阵, 中位模板, ±1SD, 逐搏相关)。"""
    M = np.array([resample_segment(s, npts) for s in segs])
    tm0 = np.median(M, axis=0)
    beats = []
    for m in M:
        best = (-9.0, 0)
        for s in range(-12, 13):
            c = np.corrcoef(np.roll(m, s), tm0)[0, 1]
            if c > best[0]:
                best = (c, s)
        beats.append(np.roll(m, best[1]))
    Mb = np.array(beats)
    tm = np.median(Mb, axis=0)
    sd = Mb.std(axis=0)
    k = int(np.argmax(tm))
    Mb, tm, sd = np.roll(Mb, -k, axis=1), np.roll(tm, -k), np.roll(sd, -k)
    r = np.array([np.corrcoef(m, tm)[0, 1] for m in Mb])
    return Mb, tm, sd, r


def fold(z, p, npts=NPTS):
    """按固定周期折叠（不互相关对齐），返回指标与模板。"""
    pairs = onset_pairs(z)
    if len(pairs) < 3:
        return None
    M = np.array([resample_segment(z[u:v], npts) for u, v in pairs])
    tm = np.median(M, axis=0)
    res = M - tm
    return dict(n=len(M), r=float(np.median([np.corrcoef(m, tm)[0, 1] for m in M])),
                p2p=float(np.ptp(tm)), amp=float(tm.std()),
                snr=float(tm.std() / (res.std() + 1e-9)), template=tm, pairs=pairs)


def best_run(r, n=NBEAT):
    """相关序列滑窗，返回 (最优窗口下标, 该窗口平均相关)。"""
    if len(r) < n:
        return None, float("nan")
    scores = [float(np.mean(r[i:i + n])) for i in range(len(r) - n + 1)]
    i = int(np.argmax(scores))
    return np.arange(i, i + n), scores[i]


# ---------------------------------------------------------------- 指标
def file_metrics(path):
    x = load(path)
    rec = dict(file=Path(path).name, valid=not is_ramp(x))
    if not rec["valid"]:
        return rec
    z, bad, pat = proc(x)
    p, r2 = fundamental_period(z)
    f = fold(z, p)
    rec.update(std=float(x.std()), art_p2p=float(np.ptp(pat)), art_std=float(pat.std()),
               spikes=float(np.mean(bad) * 100),
               clip=float(np.mean((x <= 0) | (x >= 255)) * 100),
               p=p, r2=r2, amp_f0=amp_at(z, p))
    if f:
        rec.update(beats=f["n"], r=f["r"], p2p=f["p2p"], snr=f["snr"])
    return rec


def pick_segment(files):
    """在全部有效文件里挑最稳的 NBEAT 个连续搏动（互相关对齐后的相关最大）。"""
    best = None
    for path in files:
        x = load(path)
        if is_ramp(x):
            continue
        z, _, _ = proc(x)
        p, _ = fundamental_period(z)
        pairs = onset_pairs(z)
        if len(pairs) < NBEAT:
            continue
        M, tm, sd, r = ensemble([z[u:v] for u, v in pairs])
        idx, score = best_run(r)
        if idx is None or np.isnan(score):
            continue
        if best is None or score > best["score"]:
            best = dict(file=path, x=x, z=z, p=p, pairs=pairs, M=M, tm=tm, sd=sd,
                        r=r, sel=idx, score=score,
                        s=pairs[idx[0]][0], e=pairs[idx[-1]][1],
                        p2p=float(np.ptp(tm)),
                        snr=float(tm.std() / ((M - tm).std() + 1e-9)))
    return best


# ---------------------------------------------------------------- 出图
def plot_overview(day, best, out):
    x, z = best["x"], best["z"]
    S, E = best["s"], best["e"]
    ph = np.linspace(0, 100, NPTS)
    t = (np.arange(len(x)) - len(x) / 2) / FS

    fig = plt.figure(figsize=(13.5, 9.6))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.15, 1], hspace=0.42, wspace=0.33)

    ax = fig.add_subplot(gs[0, :2])
    ax.plot(t, x - np.median(x), lw=0.6, color="0.62", label="raw")
    ax.plot(t, z, lw=1.0, color="#c53030", label="processed")
    ax.axvspan((S - len(x) / 2) / FS, (E - len(x) / 2) / FS, color="#3182ce", alpha=0.15)
    ax.set_xlabel(f"time / s (fs = {FS:.0f} Hz assumed)")
    ax.set_ylabel("counts")
    ax.set_title(f"(a) {Path(best['file']).stem}: 750 samples, selected beats shaded")
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(alpha=0.3)

    ax = fig.add_subplot(gs[0, 2])
    k0 = 60
    ax.plot(np.arange(k0, k0 + 45), x[k0:k0 + 45], "o-", ms=3, lw=1, color="0.3")
    for m in range(NQ):
        ax.axvline(k0 + m, color="#3182ce", lw=0.5, alpha=0.4)
    ax.set_title(f"(b) raw zoom: additive artifact with\nperiod exactly {NQ} samples (= fs/{NQ})",
                 fontsize=9)
    ax.set_xlabel("sample")
    ax.set_ylabel("counts")
    ax.grid(alpha=0.3)

    ax = fig.add_subplot(gs[1, 0:2])
    ax.plot(np.arange(S, E) / FS, x[S:E] - np.median(x[S:E]), lw=0.7, color="0.62", label="raw")
    ax.plot(np.arange(S, E) / FS, z[S:E], lw=1.4, color="#c53030", label="processed")
    for i in best["sel"]:
        ax.axvline(best["pairs"][i][0] / FS, color="#2b6cb0", lw=0.7, ls="--")
    ax.set_xlabel("time / s")
    ax.set_ylabel("counts")
    ax.set_title(f"(c) selected segment: {len(best['sel'])} consecutive beats "
                 f"(samples {S}-{E}, p = {best['p']:.1f} pts)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    ax = fig.add_subplot(gs[1, 2])
    for i, m in enumerate(best["M"]):
        ax.plot(ph, m, lw=0.6, color="0.6" if i not in best["sel"] else "#2b6cb0")
    ax.fill_between(ph, best["tm"] - best["sd"], best["tm"] + best["sd"],
                    color="#c53030", alpha=0.18)
    ax.plot(ph, best["tm"], lw=2.4, color="#c53030")
    ax.set_xlabel("cardiac phase / %")
    ax.set_ylabel("counts")
    ax.set_title(f"(d) ensemble: median +/-1 SD\nselected r = {best['score']:.2f}, "
                 f"p2p = {best['p2p']:.1f}, SNR = {best['snr']:.2f}", fontsize=9)
    ax.grid(alpha=0.3)

    fig.suptitle(f"{day.name} UF-MEC: best segment ({Path(best['file']).stem})", fontsize=13)
    fig.savefig(out / "overview.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_spectrum(day, best, out):
    z, p = best["z"], best["p"]
    f, pxx = signal.periodogram(z - z.mean(), fs=FS, window="hann",
                                detrend="linear", nfft=4096)
    band = (f > 0.3) & (f < 10)
    amp = 2 * np.abs(pxx) * np.sqrt(2)
    f0 = FS / p

    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.plot(f[band], amp[band], lw=0.9, color="#2b6cb0")
    top = amp[band].max()
    for k in range(1, 7):
        ax.axvline(k * f0, color="#c53030", ls="--", lw=0.7)
        ax.text(k * f0, top * 0.88, f"{k}f0", fontsize=7, color="#c53030", ha="center")
    ax.set_xlim(0.3, 10)
    ax.set_xlabel("frequency / Hz")
    ax.set_ylabel("amplitude / counts")
    ax.set_title(f"{day.name} spectrum ({Path(best['file']).stem}): "
                 f"f0 = {f0:.2f} Hz = {60 * f0:.0f} bpm")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "spectrum.png", dpi=300)
    plt.close(fig)


# ---------------------------------------------------------------- 入口
def run_day(day):
    """一天数据：raw/*.mat → output/ 下的指标、报表与两张图。"""
    day = Path(day)
    out = day / "code-draft" / "output"
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(glob.glob(str(day / "raw" / "*.mat")))
    if not files:
        raise SystemExit(f"no .mat in {day / 'raw'}")

    rows = [file_metrics(f) for f in files]
    valid = [r for r in rows if r["valid"]]

    cols = ["file", "valid", "std", "art_p2p", "art_std", "spikes", "clip",
            "p", "r2", "amp_f0", "beats", "r", "p2p", "snr"]
    with open(out / "metrics.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})

    def med(key):
        return float(np.median([r[key] for r in valid if key in r]))

    P = np.array([r["p"] for r in valid])
    summary = dict(day=day.name, fs=FS, n_files=len(files), n_valid=len(valid),
                   std=med("std"), art_p2p=med("art_p2p"), art_std=med("art_std"),
                   spikes=med("spikes"), clip=med("clip"),
                   p_med=float(np.median(P)), p_iqr=float(np.subtract(*np.percentile(P, [75, 25]))),
                   p_min=float(P.min()), p_max=float(P.max()),
                   amp_f0=med("amp_f0"), r2=med("r2"),
                   r=med("r"), p2p=med("p2p"), snr=med("snr"))

    best = pick_segment(files)
    if best is None:
        raise SystemExit("no valid segment found")
    summary.update(best_file=Path(best["file"]).name,
                   best_span=[int(best["s"]), int(best["e"])],
                   best_r=float(best["score"]), best_p2p=float(best["p2p"]),
                   best_snr=float(best["snr"]))
    (out / "metrics.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")

    np.savetxt(out / "best_segment.csv",
               np.c_[np.arange(best["s"], best["e"]),
                     best["x"][best["s"]:best["e"]],
                     best["z"][best["s"]:best["e"]]],
               delimiter=",", header="sample,raw_counts,processed_counts",
               comments="", fmt="%d,%.1f,%.3f")
    plot_overview(day, best, out)
    plot_spectrum(day, best, out)

    print(f"[{day.name}] files={len(files)} valid={len(valid)} | "
          f"p={summary['p_med']:.2f} pts (IQR {summary['p_iqr']:.2f}, "
          f"R2 {summary['r2'] * 100:.0f}%) | f0={FS / summary['p_med']:.2f} Hz "
          f"= {60 * FS / summary['p_med']:.0f} bpm")
    print(f"  art(fs/{NQ}) p2p={summary['art_p2p']:.1f} counts | fold: r={summary['r']:.2f} "
          f"p2p={summary['p2p']:.1f} SNR={summary['snr']:.2f}")
    print(f"  best: {summary['best_file']} samples {best['s']}-{best['e']} "
          f"({len(best['sel'])} beats, r={summary['best_r']:.2f}, "
          f"p2p={summary['best_p2p']:.1f}, SNR={summary['best_snr']:.2f})")
    print(f"  wrote {out}/metrics.csv metrics.json best_segment.csv overview.png spectrum.png")
    return summary
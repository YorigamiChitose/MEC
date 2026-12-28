"""UF-MEC 前臂血流实验：原始记录 → 可分析片段的完整处理。

压缩自原始分析脚本（analysis15/a20、a21、a32，analysis21/b13、b18-b21），两步走：

1. **预处理（本文件 `build_segments`）**：把一天的 `raw/recNN.mat` 整理成"可分析片段"
   - 剔除导出 bug 的坏文件（内容为 1..750 序号斜坡）
   - 按采集时间分场次：间隔 > MAX_GAP_S 视为断开，另起片段
   - 场次内用"同索引逐点吻合率（±1 count）"做相似度聚类：同一段数据的重复保存
     取平均（降噪），得到单个代表窗口
   - 相邻代表窗口若存在**可验证的重叠**（整数位移下吻合率 ≥ OVERLAP_MATCH）
     则去重后拼接成更长的片段
2. **分析（`run_day`）**：对每个片段做 去尖峰 → 去 fs/5 伪影 → MA5 + 低通
   → 多谐波定基频 → 折叠/互相关集成 → 指标与图

数据：每份记录含变量 `p`，1×750 uint8（8-bit ADC 码，非 µV），无时间戳；
采样率为 FS = 125 Hz（硬件确认；750 点 = 6.0 s）。原始文件名与采集时间见 `docs/manifest.csv`。
"""

from __future__ import annotations

import csv
import datetime as dt
import glob
import json
from pathlib import Path

import numpy as np
import scipy.io as sio
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import signal

FS = 125.0                 # Hz，MEC 采集采样率（已确认）
NPTS = 160                 # 折叠/集成的相位分辨率
NQ = 5                     # fs/5 伪影周期（采样点）
P_RANGE = (50.0, 100.0)    # 基频搜索范围（采样点，125 Hz 下 0.40–0.80 s = 75–150 bpm）
PEAK_DIST = 55             # 心搏起点最小间隔（采样点）
PEAK_MIN, PEAK_MAX = 55, 110   # 相邻搏动间隔的合理范围（≈68–136 bpm @ fs 125 Hz）
NBEAT = 5                  # 展示用连续搏动数

MAX_GAP_S = 750 / FS       # 记录间隔超过它 → 认为采集断开，另起片段（= 窗口长度 / fs = 6 s）
SIM_TOL = 1                # 重叠判定容差（ADC count）
SIG_CORR = 0.95            # 去噪后波形相关 ≥ 该值 → 视为同一段数据的重复保存
OVERLAP_MATCH = 0.95       # 重叠拼接要求的吻合率
OVERLAP_MIN = 100          # 最少重叠采样点


# ================================================================ 1. 预处理
def load_records(day):
    """按文件名顺序读入一天的全部记录，并读 manifest 里的采集时间。"""
    day = Path(day)
    times = {}
    manifest = day / "docs" / "manifest.csv"
    if manifest.exists():
        with open(manifest, newline="") as fh:
            for row in csv.DictReader(fh):
                times[row["rec"]] = dt.datetime.fromisoformat(row["captured_at"])

    recs = []
    for path in sorted(glob.glob(str(day / "raw" / "*.mat"))):
        name = Path(path).name
        x = sio.loadmat(path)["p"].ravel().astype(float)
        recs.append(dict(rec=name, x=x, valid=not is_ramp(x),
                         t=times.get(name), session=None, segment=None, action=""))
    return recs


def is_ramp(x):
    """导出 bug 的文件内容是 1,2,3,...,750 的序号斜坡。"""
    return bool(np.all(np.diff(x) == 1))


def signal_corr(a, b):
    """去噪后波形的相关系数（去 DC / 伪影 / 漂移后再比，避免被 ADC 噪声与基线主导）。"""
    za, zb = proc(a)[0], proc(b)[0]
    if za.std() < 1e-9 or zb.std() < 1e-9:
        return 0.0
    return float(np.corrcoef(za, zb)[0, 1])


def overlap_shift(a, b, tol=SIM_TOL, min_ov=OVERLAP_MIN):
    """找 b 相对 a 的整数位移 d（b[0] 对齐 a[d]），使重叠区吻合率最大。"""
    best_d, best_f = 0, 0.0
    for d in range(0, len(a) - min_ov + 1):
        lo, hi = d, min(len(a), d + len(b))
        seg_a, seg_b = a[lo:hi], b[lo - d:hi - d]
        if len(seg_a) < min_ov:
            break
        f = float(np.mean(np.abs(seg_a - seg_b) <= tol))
        if f > best_f:
            best_d, best_f = d, f
    return best_d, best_f


def cluster_indices(vectors, threshold=SIG_CORR):
    """按时间顺序聚类：与已有簇成员的波形相关均值 ≥ 阈值 → 视为重复保存并入。"""
    clusters = []
    for i, v in enumerate(vectors):
        for cl in clusters:
            if np.mean([signal_corr(vectors[j], v) for j in cl]) >= threshold:
                cl.append(i)
                break
        else:
            clusters.append([i])
    return clusters


def build_segments(recs):
    """原始记录 → 可分析片段。返回 (segments, records_report)。"""
    valid = [r for r in recs if r["valid"]]
    for r in recs:
        if not r["valid"]:
            r["action"] = "dropped: ramp bug"

    # --- 分场次：间隔过大视为断开
    sessions, cur = [], []
    for r in valid:
        if cur and r["t"] and cur[-1]["t"] and (r["t"] - cur[-1]["t"]).total_seconds() > MAX_GAP_S:
            sessions.append(cur)
            cur = []
        cur.append(r)
    if cur:
        sessions.append(cur)

    segments = []
    for si, sess in enumerate(sessions, 1):
        for r in sess:
            r["session"] = si
        # --- 场次内去重：相似记录取平均
        clusters = cluster_indices([r["x"] for r in sess])
        members = []
        for cl in clusters:
            xs = np.array([sess[i]["x"] for i in cl])
            members.append(dict(x=xs.mean(axis=0), recs=[sess[i] for i in cl],
                                session=si))
        # --- 相邻代表窗口若可验证重叠则拼接
        for m in members:
            prev = segments[-1] if segments else None
            if prev and prev["session"] == si:
                d, f = overlap_shift(prev["x"], m["x"])
                if f >= OVERLAP_MATCH:
                    ov = len(prev["x"]) - d
                    tail = m["x"][ov:]
                    prev["x"] = np.concatenate([prev["x"][:d], 0.5 * (prev["x"][d:] + m["x"][:ov]), tail])
                    prev["recs"] += m["recs"]
                    prev["joins"].append(dict(overlap=ov, match=round(f, 3)))
                    for r in m["recs"]:
                        r["action"] = "stitched"
                        r["segment"] = prev["id"] if "id" in prev else None
                    continue
            m.update(id=len(segments) + 1, joins=[])
            segments.append(m)
            for r in m["recs"]:
                r["action"] = "single" if len(m["recs"]) == 1 else f"averaged x{len(m['recs'])}"
                r["segment"] = m["id"]

    # 统一给 record 报告补上 segment id
    for s in segments:
        for r in s["recs"]:
            r["segment"] = s["id"]
    for r in recs:
        if r["segment"] is None:
            r["segment"] = 0
    return segments, recs


# ================================================================ 2. 信号处理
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


def harmonic_r2(y, p, nharm=3):
    """用 1..nharm 阶谐波拟合，返回解释方差比例（阶数固定，比较才公平）。"""
    t = np.arange(len(y))
    z = y - np.polyval(np.polyfit(t, y, 1), t)
    z = z - z.mean()
    basis = np.column_stack([np.exp(2j * np.pi * k * t / p) for k in range(1, nharm + 1)])
    coef, *_ = np.linalg.lstsq(basis, z, rcond=None)
    return float(1 - np.var(z - (basis @ coef).real) / np.var(z))


def fundamental_period(y, prange=P_RANGE):
    ps = np.arange(prange[0], prange[1], 0.02)
    ev = np.array([harmonic_r2(y, p) for p in ps])
    k = int(np.argmax(ev))
    return float(ps[k]), float(ev[k])


def amp_at(y, p):
    t = np.arange(len(y))
    z = y - np.polyval(np.polyfit(t, y, 1), t)
    z = z - z.mean()
    return float(abs(z @ np.exp(-2j * np.pi * t / p)) * 2 / len(z))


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
    if len(r) < n:
        return None, float("nan")
    scores = [float(np.mean(r[i:i + n])) for i in range(len(r) - n + 1)]
    i = int(np.argmax(scores))
    return np.arange(i, i + n), scores[i]


# ================================================================ 3. 指标与图
def segment_metrics(seg):
    x = seg["x"]
    z, bad, pat = proc(x)
    p, r2 = fundamental_period(z)
    f = fold(z, p)
    rec = dict(segment=f"seg{seg['id']:02d}", n_samples=len(x),
               duration_s=round(len(x) / FS, 2),
               kind=f"average x{len(seg['recs'])}" if len(seg["recs"]) > 1 else "single",
               sources=";".join(r["rec"] for r in seg["recs"]),
               std=float(x.std()), art_p2p=float(np.ptp(pat)), art_std=float(pat.std()),
               spikes=float(np.mean(bad) * 100),
               clip=float(np.mean((x <= 0) | (x >= 255)) * 100),
               p=p, r2=r2, amp_f0=amp_at(z, p))
    if f:
        rec.update(beats=f["n"], r=f["r"], p2p=f["p2p"], snr=f["snr"])
    return rec


def pick_segment(segments):
    best = None
    for seg in segments:
        x = seg["x"]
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
            best = dict(seg=seg, x=x, z=z, p=p, pairs=pairs, M=M, tm=tm, sd=sd,
                        r=r, sel=idx, score=score,
                        s=pairs[idx[0]][0], e=pairs[idx[-1]][1],
                        p2p=float(np.ptp(tm)),
                        snr=float(tm.std() / ((M - tm).std() + 1e-9)))
    return best


def plot_overview(day, best, out):
    x, z = best["x"], best["z"]
    S, E = best["s"], best["e"]
    name = f"seg{best['seg']['id']:02d} ({Path(best['seg']['recs'][0]['rec']).stem}, " \
           f"{len(best['seg']['recs'])} rec)"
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
    ax.set_title(f"(a) {name}: {len(x)} samples, selected beats shaded")
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(alpha=0.3)

    ax = fig.add_subplot(gs[0, 2])
    k0, k1 = 60, 105
    ax.plot(np.arange(k0, k1), x[k0:k1], "o-", ms=3, lw=1, color="0.3")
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

    fig.suptitle(f"{day.name} UF-MEC: best segment", fontsize=13)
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
    ax.set_title(f"{day.name} spectrum (seg{best['seg']['id']:02d}): "
                 f"f0 = {f0:.2f} Hz = {60 * f0:.0f} bpm")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "spectrum.png", dpi=300)
    plt.close(fig)


# ================================================================ 4. 入口
def run_day(day, out=None):
    """raw/recNN.mat → 可分析片段（segNN.mat）+ 指标 + 报表 + 两张图。

    out 默认 <day>/code-draft/output；可指向别处（例如 analysis 实验的 ref/）。
    """
    day = Path(day)
    out = Path(out) if out else day / "code-draft" / "output"
    out.mkdir(parents=True, exist_ok=True)

    recs = load_records(day)
    if not recs:
        raise SystemExit(f"no .mat in {day / 'raw'}")
    segments, recs = build_segments(recs)

    # --- 片段落盘
    for s in segments:
        sio.savemat(out / f"seg{s['id']:02d}.mat",
                    dict(p=s["x"].reshape(1, -1), fs=FS, kind=f"{len(s['recs'])} rec",
                         sources=";".join(r["rec"] for r in s["recs"])))
    with open(out / "segments.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["segment", "n_samples", "duration_s", "n_records", "kind",
                    "sources", "joins"])
        for s in segments:
            w.writerow([f"seg{s['id']:02d}", len(s["x"]), f"{len(s['x']) / FS:.2f}",
                        len(s["recs"]),
                        "single" if len(s["recs"]) == 1 else f"average x{len(s['recs'])}",
                        ";".join(r["rec"] for r in s["recs"]),
                        ";".join(f"d={j['overlap']}@{j['match']}" for j in s["joins"])])
    with open(out / "records.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["rec", "captured_at", "session", "segment", "action"])
        for r in recs:
            w.writerow([r["rec"], r["t"].isoformat() if r["t"] else "", r["session"] or "",
                        f"seg{r['segment']:02d}" if r["segment"] else "", r["action"]])

    # --- 指标
    rows = [segment_metrics(s) for s in segments]
    cols = ["segment", "n_samples", "duration_s", "kind", "sources", "std", "art_p2p",
            "art_std", "spikes", "clip", "p", "r2", "amp_f0", "beats", "r", "p2p", "snr"]
    with open(out / "metrics.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})

    def med(key):
        return float(np.median([r[key] for r in rows if key in r]))

    P = np.array([r["p"] for r in rows if "p" in r])
    summary = dict(day=day.name, fs=FS,
                   n_records=len(recs), n_valid=sum(r["valid"] for r in recs),
                   n_segments=len(segments),
                   n_sessions=len({r["session"] for r in recs if r["session"]}),
                   n_averaged=sum(1 for s in segments if len(s["recs"]) > 1),
                   n_stitched=sum(1 for s in segments if s["joins"]),
                   total_duration_s=round(sum(len(s["x"]) for s in segments) / FS, 1),
                   std=med("std"), art_p2p=med("art_p2p"), art_std=med("art_std"),
                   spikes=med("spikes"), clip=med("clip"),
                   p_med=float(np.median(P)), p_iqr=float(np.subtract(*np.percentile(P, [75, 25]))),
                   p_min=float(P.min()), p_max=float(P.max()),
                   amp_f0=med("amp_f0"), r2=med("r2"),
                   r=med("r"), p2p=med("p2p"), snr=med("snr"))

    best = pick_segment(segments)
    if best is None:
        raise SystemExit("no valid segment found")
    summary.update(best_segment=f"seg{best['seg']['id']:02d}",
                   best_sources=";".join(r["rec"] for r in best["seg"]["recs"]),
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

    print(f"[{day.name}] recs={len(recs)} (valid {summary['n_valid']}) "
          f"→ sessions={summary['n_sessions']} segments={summary['n_segments']} "
          f"(averaged {summary['n_averaged']}, stitched {summary['n_stitched']}), "
          f"{summary['total_duration_s']:.0f} s total")
    print(f"  p={summary['p_med']:.2f} pts (IQR {summary['p_iqr']:.2f}, R2 {summary['r2'] * 100:.0f}%)"
          f" | f0={FS / summary['p_med']:.2f} Hz = {60 * FS / summary['p_med']:.0f} bpm"
          f" | art p2p={summary['art_p2p']:.1f}")
    print(f"  best {summary['best_segment']} (span {best['s']}-{best['e']}, "
          f"{len(best['sel'])} beats): r={summary['best_r']:.2f}, "
          f"p2p={summary['best_p2p']:.1f}, SNR={summary['best_snr']:.2f}")
    print(f"  wrote {out}/segNN.mat segments.csv records.csv metrics.csv metrics.json "
          f"best_segment.csv overview.png spectrum.png")
    return summary
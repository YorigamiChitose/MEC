"""26-12-28 双模态数据分析：MEC 采集（.mat）+ 脉搏传感器（adc_raw .bin）。

阶段分离：
  --stage process  读 raw/ 与 docs/manifest.csv → output/analysis.json 等
  --stage plot     只读 output/analysis.json → 图（不重算）
  --stage all      默认，process + plot

原始数据：
  raw/mec/recNN.mat   1x750 uint8，来自上位机 ECG_*.mat；MEC 采样率 = 125 Hz（用户确认）
  raw/pulse/recNN.bin 连续 uint16 小端 ESP32 12-bit ADC（0~4095），采样率 = 500 Hz（说明书确认）
                      两份为同一连续流的前后快照（后者含前者前缀）
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import scipy.io as sio
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "common" / "code" / "mec_ecg"))
import mec_ecg  # noqa: E402

# 今天的采集参数（用户确认）：MEC 125 Hz，脉搏 500 Hz。
# common/code/mec_ecg 为历史实验（75 Hz 假设）保留不动，这里在当日脚本内覆盖采样率与点域搜索范围。
mec_ecg.FS = 125.0
mec_ecg.P_RANGE = (60.0, 160.0)      # 125 Hz 下对应约 47–125 bpm
mec_ecg.PEAK_MIN, mec_ecg.PEAK_MAX = 55, 200

DAY = Path(__file__).resolve().parents[1]
FS_PULSE = 500.0  # 说明书确认：500 Hz
PULSE_PREFIX_NOTE = ""


def load_manifest():
    with open(DAY / "docs" / "manifest.csv", newline="") as fh:
        return list(csv.DictReader(fh))


def process_mec(rows):
    recs = []
    for r in sorted((r for r in rows if r["modality"] == "mec"),
                    key=lambda x: x["captured_at"]):
        p = DAY / "raw" / "mec" / r["rec"]
        x = sio.loadmat(p)["p"].ravel().astype(float)
        recs.append(dict(rec=r["rec"], x=x,
                         valid=not mec_ecg.is_ramp(x),
                         t=dt.datetime.fromisoformat(r["captured_at"]),
                         session=None, segment=None, action=""))
    segments, recs = mec_ecg.build_segments(recs)
    metrics = [mec_ecg.segment_metrics(s) for s in segments]
    best = mec_ecg.pick_segment(segments)

    out = dict(
        n_records=len(recs),
        n_valid=sum(r["valid"] for r in recs),
        n_segments=len(segments),
        fs_assumed=mec_ecg.FS,
        segments=metrics,
        records=[dict(rec=r["rec"], action=r["action"], segment=r["segment"])
                 for r in recs],
    )
    if best is not None:
        seg = best["seg"]
        out["best"] = dict(
            segment=seg["id"], sources=[r["rec"] for r in seg["recs"]],
            p_pts=float(best["p"]), fs=float(mec_ecg.FS),
            beat_s=float(best["p"] / mec_ecg.FS),
            bpm_60=float(60.0 * mec_ecg.FS / best["p"]),
            r=float(best["score"]), p2p=float(best["p2p"]), snr=float(best["snr"]),
            n_beats=len(best["pairs"]),
            s=int(best["s"]), e=int(best["e"]),
            x=[float(v) for v in best["x"]],
            z=[float(v) for v in best["z"]],
            template=[float(v) for v in best["tm"]],
            sd=[float(v) for v in best["sd"]],
            sel=[int(i) for i in best["sel"]],
            pairs=[[int(u), int(v)] for u, v in best["pairs"]],
        )
    return out


def process_pulse(rows):
    paths = sorted(DAY / "raw" / "pulse" / r["rec"]
                   for r in rows if r["modality"] == "pulse")
    streams = []
    for p in paths:
        a = np.fromfile(p, dtype="<u2")
        streams.append((p.name, a))
    # 同一连续流的快照：短文件若是长文件前缀，则只保留最长者（不丢原始文件）
    kept, dup = [], []
    for name, a in streams:
        if any(len(b) >= len(a) and np.array_equal(a, b[:len(a)]) for _, b in streams):
            if any(len(b) > len(a) and np.array_equal(a, b[:len(a)]) for _, b in streams):
                dup.append(name)
                continue
        kept.append((name, a))
    # 取最长流
    name, raw = max(kept, key=lambda kv: len(kv[1]))
    x = raw.astype(float)
    fs = FS_PULSE
    # 带通 0.5–10 Hz 去掉基线漂移与高频噪声
    sos = signal.butter(3, [0.5, 10.0], btype="bandpass", fs=fs, output="sos")
    y = signal.sosfiltfilt(sos, x - np.median(x))
    # 峰值检测（脉搏波主峰）
    peaks, props = signal.find_peaks(y, distance=int(0.35 * fs),
                                     prominence=0.35 * np.std(y))
    rr = np.diff(peaks) / fs
    rr = rr[(rr > 0.3) & (rr < 2.0)]
    hr = 60.0 / float(np.median(rr)) if len(rr) else float("nan")

    # 逐搏模板
    pre, post = int(0.25 * fs), int(0.45 * fs)
    beats = []
    for pk in peaks:
        if pk - pre >= 0 and pk + post < len(y):
            seg = y[pk - pre:pk + post]
            beats.append(seg - np.mean(seg))
    tm = np.median(np.array(beats), axis=0) if beats else np.zeros(pre + post + 1)
    snr = float(tm.std() / ((np.array(beats) - tm).std() + 1e-9)) if beats else float("nan")

    # 频谱
    f, pxx = signal.welch(y, fs=fs, nperseg=min(16384, len(y)))
    band = (f > 0.3) & (f < 8)
    f0 = float(f[band][np.argmax(pxx[band])])

    # 50 Hz 抽取用于绘图
    y50 = signal.resample_poly(y, 1, int(fs / 50.0))
    t50 = np.arange(len(y50)) / 50.0
    return dict(
        used=name, duplicates=dup, n_samples=int(len(x)), duration_s=len(x) / fs,
        fs=fs, fs_note="confirmed by pulse module manual: 500 Hz, 12-bit ADC 0-4095",
        adc_min=float(x.min()), adc_max=float(x.max()),
        adc_median=float(np.median(x)), adc_std=float(x.std()),
        n_peaks=int(len(peaks)), hr_bpm=hr,
        rr_median_s=float(np.median(rr)) if len(rr) else float("nan"),
        rr_iqr_s=float(np.percentile(rr, 75) - np.percentile(rr, 25)) if len(rr) else float("nan"),
        f0_hz=f0, template_p2p=float(np.ptp(tm)), template_snr=snr,
        n_beats_tpl=len(beats),
        peaks_s=[float(v / fs) for v in peaks],
        t50=[float(v) for v in t50[::1]],
        y50=[float(v) for v in y50],
        template=[float(v) for v in tm],
        tpl_fs=float(fs),
        tpl_pre_s=0.25,
        f=[float(v) for v in f[band]], pxx=[float(v) for v in pxx[band]],
    )



def find_alignment(rows, mec, pulse):
    """在 MEC 记录与脉搏流之间搜索最相似的对应段。

    对每条 MEC 记录（沿用 common/code/mec_ecg 的 proc 输出）在脉搏流上滑动，
    在已确认的 MEC 采样率（125 Hz）下搜索脉搏流上的时间起点，最大化归一化互相关绝对值。
    脉搏时间轴由最长快照的文件名 UTC 时间 +8 换算本地时间，反推流起点。
    """
    import re
    used = pulse["used"]
    orig = next(r["original"] for r in rows
                if r["modality"] == "pulse" and r["rec"] == used)
    m = re.search(r"(\d{4}-\d{2}-\d{2})T(\d{2})-(\d{2})-(\d{2})-(\d{3})Z", orig)
    end_utc = dt.datetime.strptime(
        f"{m.group(1)} {m.group(2)}:{m.group(3)}:{m.group(4)}.{m.group(5)}",
        "%Y-%m-%d %H:%M:%S.%f")
    end_local = end_utc + dt.timedelta(hours=8)
    fs_p = pulse["fs"]
    raw = np.fromfile(DAY / "raw" / "pulse" / used, dtype="<u2").astype(float)
    sos = signal.butter(3, [0.5, 10.0], btype="bandpass", fs=fs_p, output="sos")
    y = signal.sosfiltfilt(sos, raw - np.median(raw))
    t_start = end_local - dt.timedelta(seconds=len(y) / fs_p)

    mec_times = [dt.datetime.fromisoformat(r["captured_at"])
                 for r in rows if r["modality"] == "mec"]
    t_lo = max(0.0, (min(mec_times) - dt.timedelta(seconds=60) - t_start).total_seconds())
    t_hi = min(len(y) / fs_p, (max(mec_times) - t_start).total_seconds())

    fs_search = [mec_ecg.FS]  # 125 Hz，已确认
    xs = {}
    for r in rows:
        if r["modality"] != "mec":
            continue
        x = sio.loadmat(DAY / "raw" / "mec" / r["rec"])["p"].ravel().astype(float)
        if mec_ecg.is_ramp(x):
            continue
        z, _, _ = mec_ecg.proc(x)
        xs[r["rec"]] = (x, (z - z.mean()) / (z.std() + 1e-9))

    best = None
    for fsm in fs_search:
        yp = signal.resample_poly(y, int(round(fsm)), int(fs_p))
        Y = (yp - yp.mean()) / (yp.std() + 1e-9)
        lo = int(t_lo * fsm)
        hi = min(len(Y), int(t_hi * fsm))
        for rec, (x, X) in xs.items():
            if hi - lo < len(X):
                continue
            c = signal.correlate(Y[lo:hi + len(X)], X, mode="valid") / len(X)
            k = int(np.argmax(np.abs(c)))
            val = float(c[k])
            if best is None or abs(val) > abs(best["corr_signed"]):
                t0 = (lo + k) / fsm
                ywin = yp[int(round(t0 * fsm)):int(round(t0 * fsm)) + len(X)]
                best = dict(rec=rec, fs_mec=fsm, pulse_start_s=t0,
                            pulse_start_local=(t_start + dt.timedelta(seconds=t0)).strftime("%Y-%m-%d %H:%M:%S"),
                            n=len(X), corr_signed=val,
                            pulse_window=[float(v) for v in ywin],
                            mec_x=[float(v) for v in x],
                            mec_z=[float(v) for v in X * np.std(mec_ecg.proc(x)[0]) + np.mean(mec_ecg.proc(x)[0])],
                            mec_z_std=[float(v) for v in X])
    return best


def process(out):
    out.mkdir(parents=True, exist_ok=True)
    rows = load_manifest()
    mec = process_mec(rows)
    pulse = process_pulse(rows)
    # 对比：MEC 周期（fs=125 Hz）与脉搏心率
    b = mec.get("best")
    if b:
        mec["best"]["bpm_vs_pulse"] = pulse["hr_bpm"]
    align = find_alignment(rows, mec, pulse)
    data = dict(mec=mec, pulse=pulse, alignment=align)
    with open(out / "analysis.json", "w") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    with open(out / "mec_segments.csv", "w", newline="") as fh:
        keys = ["segment", "n_samples", "duration_s", "kind", "sources", "std",
                "art_p2p", "spikes", "clip", "p", "r2", "amp_f0", "beats",
                "r", "p2p", "snr"]
        w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for row in mec["segments"]:
            w.writerow(row)
    print(f"processed: mec segments={mec['n_segments']}, "
          f"best={b['segment'] if b else None}; pulse={pulse['used']} "
          f"HR={pulse['hr_bpm']:.1f} bpm")


def plot(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out.mkdir(parents=True, exist_ok=True)
    with open(out / "analysis.json") as fh:
        data = json.load(fh)
    mec, pulse = data["mec"], data["pulse"]

    if mec.get("best"):
        b = mec["best"]
        x = np.array(b["x"]); z = np.array(b["z"]); tm = np.array(b["template"])
        S, E = b["s"], b["e"]
        fs = b["fs"]
        fig, axes = plt.subplots(2, 2, figsize=(12, 8))
        ax = axes[0, 0]
        ax.plot(np.arange(len(x)) / fs, x - np.median(x), color="0.6", lw=0.7, label="raw")
        ax.plot(np.arange(len(x)) / fs, z, color="#c53030", lw=1.2, label="processed")
        ax.axvspan(S / fs, E / fs, color="#3182ce", alpha=0.15)
        ax.set_xlabel(f"time / s (fs = {fs:.0f} Hz)")
        ax.set_ylabel("ADC counts")
        ax.set_title(f"(a) MEC best seg{b['segment']:02d}, p={b['p_pts']:.1f} pts")
        ax.legend(fontsize=8); ax.grid(alpha=0.3)
        ax = axes[0, 1]
        for u, v in b["pairs"]:
            seg = z[u:v]
            ax.plot(np.linspace(0, 1, len(seg)), seg - np.mean(seg), color="0.7", lw=0.6)
        ax.plot(np.linspace(0, 1, len(tm)), tm - np.mean(tm), color="#c53030", lw=2,
                label=f"median template, r={b['r']:.2f}, SNR={b['snr']:.2f}")
        ax.set_xlabel("beat phase"); ax.set_ylabel("counts")
        ax.set_title("(b) MEC folded beats"); ax.legend(fontsize=8); ax.grid(alpha=0.3)
        ax = axes[1, 0]
        tm2 = np.array(b["template"]); sd = np.array(b["sd"])
        ph = np.linspace(0, 100, len(tm2))
        ax.fill_between(ph, tm2 - sd, tm2 + sd, color="#c53030", alpha=0.18)
        ax.plot(ph, tm2, color="#c53030", lw=2)
        ax.set_xlabel("beat phase / %"); ax.set_ylabel("counts")
        ax.set_title(f"(c) template p2p={b['p2p']:.1f}"); ax.grid(alpha=0.3)
        ax = axes[1, 1]
        bars = ["MEC\n(fs=125 Hz)", "Pulse\n(fs=500 Hz)"]
        vals = [b["bpm_60"], pulse["hr_bpm"]]
        ax.bar(bars, vals, color=["#c53030", "#2b6cb0"])
        for i, v in enumerate(vals):
            ax.text(i, v + 1, f"{v:.1f}", ha="center")
        ax.set_ylabel("HR / bpm")
        ax.set_title(f"(d) heart rate: pulse = {pulse['hr_bpm']:.1f} bpm")
        ax.grid(alpha=0.3, axis="y")
        fig.suptitle("26-12-28 MEC acquisition overview")
        fig.tight_layout()
        fig.savefig(out / "mec_overview.png", dpi=300, bbox_inches="tight")
        plt.close(fig)

    # pulse
    t = np.array(pulse["t50"]); y = np.array(pulse["y50"])
    pk = np.array(pulse["peaks_s"])
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    ax = axes[0, 0]
    ax.plot(t, y, color="#2b6cb0", lw=0.6)
    ax.set_xlabel("time / s"); ax.set_ylabel("filtered ADC")
    ax.set_title(f"(a) pulse {pulse['used']}, {pulse['duration_s']:.0f} s")
    ax.grid(alpha=0.3)
    ax = axes[0, 1]
    t0 = 20.0
    m = (t >= t0) & (t <= t0 + 8)
    ax.plot(t[m], y[m], color="#2b6cb0", lw=1)
    for p in pk[(pk >= t0) & (pk <= t0 + 8)]:
        ax.axvline(p, color="#c53030", ls="--", lw=0.6)
    ax.set_xlabel("time / s"); ax.set_ylabel("filtered ADC")
    ax.set_title(f"(b) pulse 8 s zoom, HR={pulse['hr_bpm']:.1f} bpm")
    ax.grid(alpha=0.3)
    ax = axes[1, 0]
    f = np.array(pulse["f"]); pxx = np.array(pulse["pxx"])
    ax.semilogy(f, pxx, color="#2b6cb0", lw=0.8)
    ax.axvline(pulse["f0_hz"], color="#c53030", ls="--", lw=0.8)
    ax.set_xlim(0.3, 8)
    ax.set_xlabel("frequency / Hz"); ax.set_ylabel("PSD")
    ax.set_title(f"(c) spectrum, f0={pulse['f0_hz']:.2f} Hz")
    ax.grid(alpha=0.3)
    ax = axes[1, 1]
    tm = np.array(pulse["template"])
    tt = (np.arange(len(tm)) - pulse["tpl_pre_s"] * pulse["tpl_fs"]) / pulse["tpl_fs"]
    ax.plot(tt, tm, color="#2b6cb0", lw=2)
    ax.set_xlabel("time relative to peak / s"); ax.set_ylabel("ADC")
    ax.set_title(f"(d) median beat: p2p={pulse['template_p2p']:.1f}, SNR={pulse['template_snr']:.2f}")
    ax.grid(alpha=0.3)
    fig.suptitle("26-12-28 pulse sensor overview")
    fig.tight_layout()
    fig.savefig(out / "pulse_overview.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("plotted: mec_overview.png, pulse_overview.png")



def plot_alignment(data, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    a = data["alignment"]
    if not a:
        return
    fs = a["fs_mec"]
    n = a["n"]
    t = np.arange(n) / fs
    mz = np.array(a["mec_z_std"])
    pz = np.array(a["pulse_window"])
    pz = (pz - pz.mean()) / (pz.std() + 1e-9)
    r = a["corr_signed"]
    sign = 1.0 if r >= 0 else -1.0

    fig = plt.figure(figsize=(13, 8.5))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1], hspace=0.38, wspace=0.25)

    ax = fig.add_subplot(gs[0, :])
    ax.plot(t, mz, color="#c53030", lw=1.6,
            label=f"MEC {a['rec']} (processed, standardized)")
    ax.plot(t, sign * pz, color="#2b6cb0", lw=1.3, ls="--",
            label=f"pulse {data['pulse']['used']} "
                  f"({'inverted' if sign < 0 else 'as-is'}, standardized)")
    ax.set_xlabel(f"time within aligned window / s  (MEC fs = {fs:.0f} Hz, confirmed)")
    ax.set_ylabel("standardized amplitude (z-score)")
    ax.set_title(f"(a) best matching segment: r = {r:+.3f}, "
                 f"pulse start {a['pulse_start_local']} "
                 f"(t = {a['pulse_start_s']:.2f} s in pulse stream)")
    ax.legend(fontsize=9, loc="upper right")
    ax.grid(alpha=0.3)

    ax = fig.add_subplot(gs[1, 0])
    x = np.array(a["mec_x"])
    ax.plot(np.arange(len(x)) / fs, x - np.median(x), color="0.62", lw=0.7, label="raw")
    ax.plot(t, np.array(a["mec_z"]) - np.median(x), color="#c53030", lw=1.2, label="processed")
    ax.set_xlabel("time / s")
    ax.set_ylabel("ADC counts")
    ax.set_title(f"(b) MEC record {a['rec']}")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    ax = fig.add_subplot(gs[1, 1])
    t50 = np.array(data["pulse"]["t50"])
    y50 = np.array(data["pulse"]["y50"])
    t0, t1 = a["pulse_start_s"], a["pulse_start_s"] + n / fs
    ax.plot(t50, y50, color="#2b6cb0", lw=0.7)
    ax.axvspan(t0, t1, color="#f6ad55", alpha=0.45, label="aligned segment")
    ax.set_xlim(max(0, t0 - 30), min(t50[-1], t1 + 30))
    ax.set_xlabel("pulse stream time / s")
    ax.set_ylabel("filtered ADC")
    ax.set_title("(c) location in pulse recording")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    fig.suptitle("26-12-28 MEC vs pulse: most similar aligned segment", fontsize=13)
    fig.savefig(out / "aligned_similarity.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"aligned: {a['rec']} vs {data['pulse']['used']} fs={fs:.0f} Hz "
          f"r={r:+.3f} at pulse t={a['pulse_start_s']:.2f} s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["process", "plot", "all"], default="all")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out = Path(args.out) if args.out else DAY / "code-draft" / "output"
    if args.stage in ("process", "all"):
        process(out)
    if args.stage in ("plot", "all"):
        plot(out)
        import json
        with open(out / "analysis.json") as fh:
            data = json.load(fh)
        plot_alignment(data, out)


if __name__ == "__main__":
    main()

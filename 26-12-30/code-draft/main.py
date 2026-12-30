"""26-12-30 四受试者（A–B–C–D）MEC + 脉搏分析。

阶段分离：
  --stage process  读 raw/{mec,pulse}/<subject>/ 与 docs/manifest.csv → output/analysis.json 等
  --stage plot     只读 output/analysis.json → 图（不重算）
  --stage all      默认，process + plot

数据：
  raw/mec/<S>/recNN.mat   1x750 uint8，fs = 125 Hz（每份 6.0 s）
  raw/pulse/<S>/recNN.bin 连续 uint16 小端 ESP32 12-bit ADC，fs = 500 Hz
  C 按用户说明没有脉搏数据。
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

import numpy as np
import scipy.io as sio
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "common" / "code" / "mec_ecg"))
import mec_ecg  # noqa: E402

DAY = Path(__file__).resolve().parents[1]
FS_PULSE = 500.0
SUBJECTS = ["A", "B", "C", "D"]
COLORS = dict(A="#c0392b", B="#1f6fd0", C="#555555", D="#2f855a")


def load_manifest():
    with open(DAY / "docs" / "manifest.csv", newline="") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------------- MEC
def process_mec(rows, subject):
    recs = []
    for r in sorted((r for r in rows if r["modality"] == "mec"),
                    key=lambda x: x["captured_at"]):
        p = DAY / "raw" / "mec" / subject / r["rec"]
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
        n_sessions=len({r["session"] for r in recs if r["session"]}),
        fs=mec_ecg.FS,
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
            bpm=float(60.0 * mec_ecg.FS / best["p"]),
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


# ---------------------------------------------------------------- pulse
def process_pulse(rows, subject):
    paths = sorted(DAY / "raw" / "pulse" / subject / r["rec"]
                   for r in rows if r["modality"] == "pulse")
    if not paths:
        return None
    streams = [(p.name, np.fromfile(p, dtype="<u2")) for p in paths]
    kept, dup = [], []
    for name, a in streams:
        is_prefix = any(len(b) > len(a) and np.array_equal(a, b[:len(a)])
                        for _, b in streams)
        if is_prefix:
            dup.append(name)
        else:
            kept.append((name, a))
    name, raw = max(kept, key=lambda kv: len(kv[1]))
    x = raw.astype(float)
    fs = FS_PULSE
    sos = signal.butter(3, [0.5, 10.0], btype="bandpass", fs=fs, output="sos")
    y = signal.sosfiltfilt(sos, x - np.median(x))
    peaks, _ = signal.find_peaks(y, distance=int(0.35 * fs),
                                 prominence=0.35 * np.std(y))
    rr = np.diff(peaks) / fs
    rr = rr[(rr > 0.3) & (rr < 2.0)]
    hr = 60.0 / float(np.median(rr)) if len(rr) else float("nan")

    pre, post = int(0.25 * fs), int(0.45 * fs)
    beats = []
    for pk in peaks:
        if pk - pre >= 0 and pk + post < len(y):
            seg = y[pk - pre:pk + post]
            beats.append(seg - np.mean(seg))
    tm = np.median(np.array(beats), axis=0) if beats else np.zeros(pre + post + 1)
    snr = float(tm.std() / ((np.array(beats) - tm).std() + 1e-9)) if beats else float("nan")

    f, pxx = signal.welch(y, fs=fs, nperseg=min(16384, len(y)))
    band = (f > 0.3) & (f < 8.0)
    # 主频以 RR 中位数为准（Welch 主峰在 A/B 上受低频运动伪迹影响）
    f0 = float(1.0 / np.median(rr)) if len(rr) else float(f[band][np.argmax(pxx[band])])

    y50 = signal.resample_poly(y, 1, int(fs / 50.0))
    t50 = np.arange(len(y50)) / 50.0
    return dict(
        used=name, duplicates=dup, n_samples=int(len(x)), duration_s=len(x) / fs,
        fs=fs, adc_min=float(x.min()), adc_max=float(x.max()),
        adc_median=float(np.median(x)), adc_std=float(x.std()),
        n_peaks=int(len(peaks)), hr_bpm=hr,
        rr_median_s=float(np.median(rr)) if len(rr) else float("nan"),
        rr_iqr_s=float(np.percentile(rr, 75) - np.percentile(rr, 25)) if len(rr) else float("nan"),
        f0_hz=f0, template_p2p=float(np.ptp(tm)), template_snr=snr,
        n_beats_tpl=len(beats),
        peaks_s=[float(v / fs) for v in peaks],
        t50=[float(v) for v in t50],
        y50=[float(v) for v in y50],
        template=[float(v) for v in tm],
        tpl_fs=float(fs), tpl_pre_s=0.25,
        f=[float(v) for v in f[band]], pxx=[float(v) for v in pxx[band]],
    )


def harmonic_amp(x, fs, freq):
    """最小二乘拟合常数 + cos/sin，返回该频率正弦幅值。"""
    t = np.arange(len(x)) / fs
    A = np.column_stack([np.ones(len(x)), np.cos(2 * np.pi * freq * t),
                         np.sin(2 * np.pi * freq * t)])
    coef, *_ = np.linalg.lstsq(A, x, rcond=None)
    return float(np.hypot(coef[1], coef[2]))


def find_alignment(rows, pulse, subject):
    """在该受试者自身脉搏流上搜索与 MEC 最相似的 6 s 窗口。"""
    used = pulse["used"]
    orig = next(r["original"] for r in rows if r["modality"] == "pulse" and r["rec"] == used)
    m = re.search(r"(\d{4}-\d{2}-\d{2})T(\d{2})-(\d{2})-(\d{2})-(\d{3})Z", orig)
    end_local = dt.datetime.strptime(
        f"{m.group(1)} {m.group(2)}:{m.group(3)}:{m.group(4)}.{m.group(5)}",
        "%Y-%m-%d %H:%M:%S.%f") + dt.timedelta(hours=8)
    fs_p = pulse["fs"]
    raw = np.fromfile(DAY / "raw" / "pulse" / subject / used, dtype="<u2").astype(float)
    sos = signal.butter(3, [0.5, 10.0], btype="bandpass", fs=fs_p, output="sos")
    y = signal.sosfiltfilt(sos, raw - np.median(raw))
    t_start = end_local - dt.timedelta(seconds=len(y) / fs_p)
    mec_times = [dt.datetime.fromisoformat(r["captured_at"])
                 for r in rows if r["modality"] == "mec"]
    t_lo = max(0.0, (min(mec_times) - dt.timedelta(seconds=60) - t_start).total_seconds())
    t_hi = min(len(y) / fs_p, (max(mec_times) - t_start).total_seconds())

    xs = {}
    for r in rows:
        if r["modality"] != "mec":
            continue
        x = sio.loadmat(DAY / "raw" / "mec" / subject / r["rec"])["p"].ravel().astype(float)
        if mec_ecg.is_ramp(x):
            continue
        z, _, _ = mec_ecg.proc(x)
        xs[r["rec"]] = (x, (z - z.mean()) / (z.std() + 1e-9))

    fsm = mec_ecg.FS
    yp = signal.resample_poly(y, int(round(fsm)), int(fs_p))
    Y = (yp - yp.mean()) / (yp.std() + 1e-9)
    cs = np.concatenate([[0.0], np.cumsum(Y)])
    cs2 = np.concatenate([[0.0], np.cumsum(Y * Y)])
    lo = int(t_lo * fsm)
    hi = min(len(Y), int(t_hi * fsm))
    best = None
    for rec, (x, X) in xs.items():
        n = len(X)
        if hi - lo < n:
            continue
        sub = Y[lo:hi + n]
        c = signal.correlate(sub, X, mode="valid")
        idx = np.arange(len(c)) + lo
        mu = (cs[idx + n] - cs[idx]) / n
        var = (cs2[idx + n] - cs2[idx]) / n - mu ** 2
        cc = c / (n * np.sqrt(np.maximum(var, 1e-12)))
        k = int(np.argmax(np.abs(cc)))
        val = float(cc[k])
        if best is None or abs(val) > abs(best["corr_signed"]):
            t0 = (lo + k) / fsm
            i0 = int(round(t0 * fsm))
            ywin = yp[i0:i0 + n]
            f0 = 1.0 / pulse["rr_median_s"] if pulse.get("rr_median_s") else pulse["f0_hz"]
            mf1 = harmonic_amp(X, fsm, f0)
            mf2 = harmonic_amp(X, fsm, 2 * f0)
            pf1 = harmonic_amp(ywin, fsm, f0)
            pf2 = harmonic_amp(ywin, fsm, 2 * f0)
            best = dict(
                rec=rec, fs_mec=fsm, pulse_start_s=t0,
                pulse_start_local=(t_start + dt.timedelta(seconds=t0)).strftime("%Y-%m-%d %H:%M:%S"),
                n=n, corr_signed=val,
                pulse_window=[float(v) for v in ywin],
                mec_x=[float(v) for v in x],
                mec_z=[float(v) for v in X],
                mec_z_std=[float(v) for v in X],
                f0_hz=float(f0),
                mec_f1_amp=float(mf1), mec_f2_amp=float(mf2),
                mec_f2_f0=float(mf2 / (mf1 + 1e-12)),
                pulse_f1_amp=float(pf1), pulse_f2_amp=float(pf2),
                pulse_f2_f0=float(pf2 / (pf1 + 1e-12)),
            )
    return best


# ---------------------------------------------------------------- process
def process(out):
    out.mkdir(parents=True, exist_ok=True)
    all_rows = load_manifest()
    data = dict(meta=dict(fs_mec=int(mec_ecg.FS), fs_pulse=FS_PULSE,
                          subjects=SUBJECTS),
                subjects={})
    seg_rows = []
    summary_rows = []
    for s in SUBJECTS:
        rows = [r for r in all_rows if r["subject"] == s]
        mec = process_mec(rows, s)
        pulse = process_pulse(rows, s)
        align = find_alignment(rows, pulse, s) if pulse else None
        data["subjects"][s] = dict(mec=mec, pulse=pulse, alignment=align)
        for m in mec["segments"]:
            seg_rows.append(dict(subject=s, **m))
        b = mec.get("best") or {}
        p = pulse or {}
        a = align or {}
        summary_rows.append(dict(
            subject=s,
            mec_records=mec["n_records"],
            mec_valid=mec["n_valid"],
            mec_sessions=mec["n_sessions"],
            mec_segments=mec["n_segments"],
            best_segment=b.get("segment", ""),
            best_source=";".join(b.get("sources", [])),
            mec_p=b.get("p_pts", ""),
            mec_bpm=b.get("bpm", ""),
            mec_r=b.get("r", ""),
            mec_p2p=b.get("p2p", ""),
            mec_snr=b.get("snr", ""),
            pulse_used=p.get("used", ""),
            pulse_duration_s=p.get("duration_s", ""),
            pulse_hr_bpm=p.get("hr_bpm", ""),
            pulse_rr_s=p.get("rr_median_s", ""),
            pulse_rr_iqr_s=p.get("rr_iqr_s", ""),
            pulse_f0_hz=p.get("f0_hz", ""),
            pulse_template_p2p=p.get("template_p2p", ""),
            pulse_template_snr=p.get("template_snr", ""),
            align_rec=a.get("rec", ""),
            align_corr=a.get("corr_signed", ""),
            align_pulse_local=a.get("pulse_start_local", ""),
            align_f0_hz=a.get("f0_hz", ""),
            mec_f2_f0=a.get("mec_f2_f0", ""),
            pulse_f2_f0=a.get("pulse_f2_f0", ""),
        ))
        print(f"[{s}] MEC rec={mec['n_records']} seg={mec['n_segments']} "
              f"best={b.get('segment')} p={b.get('p_pts', float('nan')):.1f} "
              f"bpm={b.get('bpm', float('nan')):.1f} | pulse="
              f"{p.get('used')} HR={p.get('hr_bpm', float('nan')):.1f} | "
              f"align={a.get('rec')} r={a.get('corr_signed', float('nan')):+.3f}")

    with open(out / "analysis.json", "w") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    with open(out / "mec_segments.csv", "w", newline="") as fh:
        keys = ["subject", "segment", "n_samples", "duration_s", "kind", "sources",
                "std", "art_p2p", "spikes", "clip", "p", "r2", "amp_f0",
                "beats", "r", "p2p", "snr"]
        w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for row in seg_rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v)
                        for k, v in row.items()})
    with open(out / "subject_summary.csv", "w", newline="") as fh:
        keys = list(summary_rows[0].keys())
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for row in summary_rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v)
                        for k, v in row.items()})
    print("wrote analysis.json, mec_segments.csv, subject_summary.csv")


# ---------------------------------------------------------------- plot
def plot(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out.mkdir(parents=True, exist_ok=True)
    with open(out / "analysis.json") as fh:
        data = json.load(fh)
    subs = data["subjects"]

    # 1) MEC overview: 2x2 best processed segments
    fig, axes = plt.subplots(2, 2, figsize=(12, 7), sharex=True)
    for ax, s in zip(axes.ravel(), SUBJECTS):
        m = subs[s]["mec"]
        b = m.get("best")
        if not b:
            ax.set_title(f"({s}) no valid segment")
            continue
        x = np.array(b["x"]); z = np.array(b["z"]); fs = b["fs"]
        t = np.arange(len(x)) / fs
        ax.plot(t, x - np.median(x), color="0.75", lw=0.6, label="raw")
        ax.plot(t, z, color=COLORS[s], lw=1.3, label="processed")
        ax.set_title(f"{s}: seg{b['segment']:02d} ({','.join(b['sources'])}), "
                     f"p={b['p_pts']:.1f} pts ({b['bpm']:.1f} bpm), "
                     f"r={b['r']:.2f}, p2p={b['p2p']:.1f}, SNR={b['snr']:.2f}",
                     fontsize=8)
        ax.set_ylabel("MEC counts")
        ax.grid(alpha=0.3)
        if s == "C":
            ax.legend(fontsize=7)
    for ax in axes[-1]:
        ax.set_xlabel("time / s (fs = 125 Hz)")
    fig.suptitle("26-12-30 MEC best segments per subject")
    fig.tight_layout()
    fig.savefig(out / "mec_overview.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # 2) Pulse overview: A/B/D rows x (6s zoom | PSD)
    have = [s for s in SUBJECTS if subs[s]["pulse"]]
    fig, axes = plt.subplots(len(have), 2, figsize=(12, 3.2 * len(have)))
    if len(have) == 1:
        axes = axes.reshape(1, 2)
    for i, s in enumerate(have):
        p = subs[s]["pulse"]
        t = np.array(p["t50"]); y = np.array(p["y50"])
        pk = np.array(p["peaks_s"])
        ax = axes[i, 0]
        t0 = min(20.0, max(0.0, (t[-1] - 8.0) / 2))
        sel = (t >= t0) & (t <= t0 + 8)
        ax.plot(t[sel], y[sel], color=COLORS[s], lw=1.0)
        for q in pk[(pk >= t0) & (pk <= t0 + 8)]:
            ax.axvline(q, color="0.4", ls="--", lw=0.5)
        ax.set_title(f"{s}: pulse zoom, HR={p['hr_bpm']:.1f} bpm, "
                     f"RR={p['rr_median_s']:.3f} s", fontsize=9)
        ax.set_xlabel("time / s")
        ax.set_ylabel("filtered ADC")
        ax.grid(alpha=0.3)
        ax = axes[i, 1]
        f = np.array(p["f"]); pxx = np.array(p["pxx"])
        ax.semilogy(f, pxx, color=COLORS[s], lw=0.8)
        ax.axvline(p["f0_hz"], color="0.35", ls="--", lw=0.7)
        ax.set_xlim(0.3, 8)
        ax.set_xlabel("frequency / Hz")
        ax.set_ylabel("PSD")
        ax.set_title(f"{s}: pulse spectrum, f0={p['f0_hz']:.2f} Hz", fontsize=9)
        ax.grid(alpha=0.3)
    fig.suptitle("26-12-30 pulse sensor overview (C has no pulse data)")
    fig.tight_layout()
    fig.savefig(out / "pulse_overview.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # 3) Aligned MEC vs pulse for A/B/D
    have_align = [s for s in SUBJECTS if subs[s]["alignment"]]
    fig, axes = plt.subplots(len(have_align), 1, figsize=(10, 2.7 * len(have_align)),
                             sharex=False)
    if len(have_align) == 1:
        axes = [axes]
    for ax, s in zip(axes, have_align):
        a = subs[s]["alignment"]
        fs = a["fs_mec"]; n = a["n"]; t = np.arange(n) / fs
        mz = np.array(a["mec_z_std"])
        pz = np.array(a["pulse_window"])
        pz = (pz - pz.mean()) / (pz.std() + 1e-9)
        r = a["corr_signed"]
        sign = 1.0 if r >= 0 else -1.0
        ax.plot(t, mz, color=COLORS[s], lw=1.5,
                label=f"MEC {a['rec']} (processed, standardized)")
        ax.plot(t, sign * pz, color="#1f6fd0", lw=1.2, ls="--",
                label=f"pulse {subs[s]['pulse']['used']} "
                      f"({'inverted' if sign < 0 else 'as-is'})")
        ax.set_ylabel("z-score")
        ax.set_title(f"{s}: r={r:+.3f}, pulse start {a['pulse_start_local']}, "
                     f"f0={a['f0_hz']:.2f} Hz, MEC f2/f0={a['mec_f2_f0']:.2f}, "
                     f"pulse f2/f0={a['pulse_f2_f0']:.2f}", fontsize=9)
        ax.legend(fontsize=7, loc="upper right")
        ax.grid(alpha=0.3)
    axes[-1].set_xlabel("time within aligned 6 s window / s (MEC fs = 125 Hz)")
    fig.suptitle("26-12-30 MEC vs pulse: best matching segment per subject")
    fig.tight_layout()
    fig.savefig(out / "aligned_similarity.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # 4) Cross-subject summary bars
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8))
    x = np.arange(len(SUBJECTS))
    mec_bpm = [subs[s]["mec"].get("best", {}).get("bpm", np.nan) for s in SUBJECTS]
    pulse_hr = [subs[s]["pulse"]["hr_bpm"] if subs[s]["pulse"] else np.nan
                for s in SUBJECTS]
    w = 0.35
    ax = axes[0]
    ax.bar(x - w / 2, mec_bpm, w, label="MEC best segment", color="#c53030")
    ax.bar(x + w / 2, pulse_hr, w, label="pulse", color="#2b6cb0")
    ax.set_xticks(x, SUBJECTS)
    ax.set_ylabel("HR / bpm")
    ax.set_title("Heart rate: MEC vs pulse")
    ax.legend(fontsize=7)
    ax.grid(alpha=0.3, axis="y")

    ax = axes[1]
    p2p = [subs[s]["mec"].get("best", {}).get("p2p", np.nan) for s in SUBJECTS]
    snr = [subs[s]["mec"].get("best", {}).get("snr", np.nan) for s in SUBJECTS]
    ax.bar(x - w / 2, p2p, w, label="template p2p", color="#c53030")
    ax.set_xticks(x, SUBJECTS)
    ax.set_ylabel("MEC template p2p / counts")
    ax2 = ax.twinx()
    ax2.bar(x + w / 2, snr, w, label="SNR", color="#2f855a")
    ax2.set_ylabel("MEC SNR")
    ax.set_title("MEC template p2p and SNR")
    ax.grid(alpha=0.3, axis="y")

    ax = axes[2]
    corr = [subs[s]["alignment"]["corr_signed"] if subs[s]["alignment"] else np.nan
            for s in SUBJECTS]
    ax.bar(x, corr, 0.5, color=[COLORS[s] for s in SUBJECTS])
    for i, v in enumerate(corr):
        if np.isfinite(v):
            ax.text(i, v + (0.02 if v >= 0 else -0.06), f"{v:+.2f}", ha="center", fontsize=8)
    ax.axhline(0, color="0.3", lw=0.6)
    ax.set_xticks(x, SUBJECTS)
    ax.set_ylabel("alignment r")
    ax.set_title("MEC-pulse max alignment correlation")
    ax.grid(alpha=0.3, axis="y")
    fig.suptitle("26-12-30 cross-subject summary")
    fig.tight_layout()
    fig.savefig(out / "subject_summary.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("plotted: mec_overview.png, pulse_overview.png, "
          "aligned_similarity.png, subject_summary.png")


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


if __name__ == "__main__":
    main()

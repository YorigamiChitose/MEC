"""26-12-24 论文 §V-G-4)「测量结果」的两张图（按双列排版尺寸出图）。

图15  三组条件的处理后 4 个心动周期                        单栏 3.4 in ≈ 8.6 cm
图16  (a)(c)(e) 逐搏相位折叠 / (b)(d)(f) 原始信号频谱        通栏 7.0 in ≈ 17.8 cm

输入：ref/analysis.json               上游 26-12-20_analysis 的产物（由本目录 justfile 的 ref 配方取入）
      ref/mec{20,15,21}/best_segment.csv  best_segment 的 raw_counts / processed_counts 两条序列
输出：code-draft/output/fig15_wave4_3cond.png
      code-draft/output/fig16_fold_psd_3cond.png
      code-draft/output/fig_values.csv   图中出现的全部数值（逐位取自 analysis.json）

口径
- fs = 125 Hz（硬件确认）；周期 p、模板 p2p、r、SNR、谱峰位置一律直接读 analysis.json，本脚本不重算。
- 图15 用 processed_counts，窗口取 analysis.json 的 span，与图13 左列是同一窗口，便于对照。
- 图16 右列用 periodogram(raw - mean, fs, hann, nfft=4096) 取平方根，与上游 fig_psd 同法。
- 三组同类面板共用纵轴；面板按行编号（每行一组，左侧折叠、右侧频谱）。
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager as fm  # noqa: E402
from scipy import signal  # noqa: E402

REF = Path(__file__).resolve().parents[1] / "ref"
OUT = Path(__file__).resolve().parent / "output"

FS = 125.0                # MEC 采样率（Hz，已确认）
W_SINGLE = 3.4            # 双列排版的单栏宽（in）
W_DOUBLE = 7.0            # 双列排版的通栏宽（in）

# 图内标注一律用英文（图注仍为中文）；条件名按论文口径对应图表
GROUPS = [
    ("blank", "Blank (no field)", "mec20"),
    ("small", "Single magnet", "mec15"),
    ("plates", "Two plate magnets", "mec21"),
]
COLORS = dict(blank="#555555", small="#c0392b", plates="#1f6fd0")


# ---------------------------------------------------------------- 字体（与论文一致：Times + 宋体）
def setup_fonts() -> list[str]:
    def norm(s: str) -> str:
        return "".join(c for c in s.lower() if c.isalnum())

    def load(dirname: str | None, key: str) -> None:
        if not dirname:
            return
        for p in sorted(Path(dirname).rglob("*")):
            if p.suffix.lower() in {".ttf", ".otf", ".ttc"} and norm(key) in norm(p.name):
                fm.fontManager.addfont(str(p))
                return

    load(os.environ.get("MEC_SERIF_LATIN_DIR"), "timesnewroman")
    load(os.environ.get("MEC_SERIF_CJK_DIR"), "sourcehanserif")
    have = {f.name for f in fm.fontManager.ttflist}
    fam = [f for f in ("Times New Roman", "Source Han Serif SC", "Source Han Serif") if f in have]
    if not fam:
        raise SystemExit("未找到西文/中文字体：需在 devShell 内运行（nix develop）")
    plt.rcParams.update({
        "font.family": fam,
        "axes.unicode_minus": False,
        "font.size": 7.5,
        "axes.labelsize": 7.5,
        "xtick.labelsize": 6.5,
        "ytick.labelsize": 6.5,
        "axes.linewidth": 0.6,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "legend.fontsize": 6,
        "savefig.dpi": 300,
    })
    return fam


# ---------------------------------------------------------------- 取数
def load_cases() -> list[dict]:
    d = json.loads((REF / "analysis.json").read_text())
    by_key = {c["key"]: c for c in d["cases"]}
    cases = []
    for key, label, dirname in GROUPS:
        c = by_key[key]
        tbl = np.genfromtxt(REF / dirname / "best_segment.csv", delimiter=",", names=True)
        raw = np.asarray(tbl["raw_counts"], dtype=float)
        proc = np.asarray(tbl["processed_counts"], dtype=float)
        jraw = np.asarray(c["raw"], dtype=float)
        if raw.shape != jraw.shape or not np.allclose(raw, jraw):
            raise SystemExit(
                f"{dirname}: best_segment.csv 与 analysis.json 的 raw 不一致，"
                "先重新生成上游：just run 26-12-20_analysis"
            )
        s, e = int(c["span"][0]), int(c["span"][1])
        cases.append(dict(
            key=key, label=label, color=COLORS[key],
            p=float(c["p"]), span=(s, e), raw=jraw, proc=proc,
            M=np.asarray(c["M"], dtype=float), tm=np.asarray(c["tm"], dtype=float),
            beats=int(c["beats"]),
            metrics={k: float(c[k]) for k in (
                "p2p_template", "p2p_proc4", "p2p_raw4", "r", "snr",
                "noise_floor", "art5_p2p", "spikes_pct", "period_s",
                "hr_bpm", "spec_peak_hz")},
        ))
    return cases


# ---------------------------------------------------------------- 图15：处理后 4 个周期
def fig_wave4(cases: list[dict]) -> None:
    ylo = min(float(np.min(c["proc"][c["span"][0]:c["span"][1]])) for c in cases)
    yhi = max(float(np.max(c["proc"][c["span"][0]:c["span"][1]])) for c in cases)
    pad = 0.08 * (yhi - ylo)

    fig, axes = plt.subplots(3, 1, figsize=(W_SINGLE, 3.1), sharex=True,
                             gridspec_kw=dict(hspace=0.16))
    for i, (ax, c) in enumerate(zip(axes, cases)):
        s, e = c["span"]
        t = (np.arange(s, e) - s) / c["p"]
        for k in range(1, int(np.ceil(t[-1])) + 1):
            ax.axvline(k, color="0.85", lw=0.35, ls=":", zorder=0)
        ax.plot(t, c["proc"][s:e], lw=0.7, color=c["color"])
        ax.set_xlim(0, 4)
        ax.set_ylim(ylo - pad, yhi + pad)
        ax.text(0.015, 0.84, f"({chr(ord('a') + i)})", transform=ax.transAxes, fontsize=7)
        ax.text(0.095, 0.84, c["label"], transform=ax.transAxes, fontsize=7)
        ax.tick_params(labelbottom=(i == 2))
    axes[-1].set_xticks([0, 1, 2, 3, 4])
    axes[-1].set_xlabel("Cardiac cycles")
    fig.supylabel("Normalized amplitude", x=0.035)
    fig.subplots_adjust(left=0.17, right=0.995, top=0.985, bottom=0.115)
    fig.savefig(OUT / "fig15_wave4_3cond.png")
    plt.close(fig)
    print("written fig15_wave4_3cond.png  "
          f"({W_SINGLE} in ≈ {W_SINGLE * 2.54:.1f} cm 宽，单栏)")


# ---------------------------------------------------------------- 图16：相位折叠 | 频谱
def fig_fold_psd(cases: list[dict]) -> None:
    beat_lo = min(float(np.min(m)) for c in cases for m in c["M"])
    beat_hi = max(float(np.max(m)) for c in cases for m in c["M"])
    pad = 0.10 * (beat_hi - beat_lo)

    spec = []
    for c in cases:
        f, pxx = signal.periodogram(c["raw"] - c["raw"].mean(), fs=FS,
                                    window="hann", nfft=4096)
        band = (f > 0.2) & (f <= 40.0)
        spec.append((f[band], np.sqrt(pxx[band])))
    spec_hi = max(float(v.max()) for _, v in spec)

    fig, axes = plt.subplots(3, 2, figsize=(W_DOUBLE, 4.3),
                             gridspec_kw=dict(hspace=0.30, wspace=0.26))
    ph = np.linspace(0.0, 100.0, int(cases[0]["tm"].size))

    for i, c in enumerate(cases):
        ax = axes[i, 0]
        for m in c["M"]:
            ax.plot(ph, m, lw=0.6, color="0.78")
        ax.plot(ph, c["tm"], lw=1.6, color=c["color"])
        ax.set_xlim(0, 100)
        ax.set_ylim(beat_lo - pad, beat_hi + pad)
        ax.text(0.015, 0.84, f"({chr(ord('a') + 2 * i)})", transform=ax.transAxes, fontsize=7)
        ax.text(0.10, 0.84, c["label"], transform=ax.transAxes, fontsize=7)
        if i == 2:
            ax.set_xlabel("Cardiac phase / %")
        if i == 1:
            ax.set_ylabel("Normalized amplitude")

        ax = axes[i, 1]
        f, v = spec[i]
        ax.semilogx(f, v, lw=0.7, color=c["color"])
        ax.axvline(FS / 5.0, color="0.45", lw=0.6, ls="--", zorder=0)
        ax.set_xlim(0.2, 40.0)
        ax.set_ylim(0, spec_hi * 1.05)
        ax.text(0.015, 0.84, f"({chr(ord('b') + 2 * i)})", transform=ax.transAxes, fontsize=7)
        if i == 0:
            ax.text(FS / 5.0 + 0.6, spec_hi * 0.55, f"{FS / 5:.0f} Hz", fontsize=6, color="0.35")
        if i == 2:
            ax.set_xlabel("Frequency / Hz")
        if i == 1:
            ax.set_ylabel("Amplitude / a.u.")

    fig.subplots_adjust(left=0.075, right=0.99, top=0.985, bottom=0.10)
    fig.savefig(OUT / "fig16_fold_psd_3cond.png")
    plt.close(fig)
    print("written fig16_fold_psd_3cond.png "
          f"({W_DOUBLE} in ≈ {W_DOUBLE * 2.54:.1f} cm 宽，通栏)")


# ---------------------------------------------------------------- 数值表（供图注/正文核对）
def write_values(cases: list[dict]) -> None:
    cols = ["key", "label", "p_points", "period_s", "hr_bpm", "p2p_template",
            "p2p_proc4", "p2p_raw4", "r", "snr", "spec_peak_hz", "art5_p2p",
            "noise_floor", "spikes_pct", "beats"]
    with open(OUT / "fig_values.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for c in cases:
            m = c["metrics"]
            w.writerow([c["key"], c["label"], f"{c['p']:.2f}", f"{m['period_s']:.4f}",
                        f"{m['hr_bpm']:.1f}", f"{m['p2p_template']:.2f}",
                        f"{m['p2p_proc4']:.2f}", f"{m['p2p_raw4']:.2f}",
                        f"{m['r']:.3f}", f"{m['snr']:.2f}", f"{m['spec_peak_hz']:.3f}",
                        f"{m['art5_p2p']:.1f}", f"{m['noise_floor']:.2f}",
                        f"{m['spikes_pct']:.2f}", c["beats"]])
    print("written fig_values.csv")
    print(f"{'条件':<12}{'p/点':>7}{'周期/s':>8}{'心率':>7}{'模板p2p':>9}"
          f"{'r':>7}{'SNR':>7}{'谱峰/Hz':>9}")
    for c in cases:
        m = c["metrics"]
        print(f"{c['label']:<12}{c['p']:>7.1f}{m['period_s']:>8.3f}{m['hr_bpm']:>7.1f}"
              f"{m['p2p_template']:>9.2f}{m['r']:>7.3f}{m['snr']:>7.2f}"
              f"{m['spec_peak_hz']:>9.2f}")


def copy_to_paper() -> None:
    raw = os.environ.get("PAPER_SECTIONS")
    if not raw:
        return
    dst = Path(raw)
    if not dst.is_dir():
        print(f"skip copy: {dst} 不存在")
        return
    for name in ("fig15_wave4_3cond.png", "fig16_fold_psd_3cond.png"):
        src = OUT / name
        if src.exists():
            shutil.copy2(src, dst / name)
            print(f"copied -> {dst / name}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("all", "process", "plot"), default="all")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    setup_fonts()
    cases = load_cases()
    if args.stage in ("all", "process"):
        write_values(cases)
    if args.stage in ("all", "plot"):
        fig_wave4(cases)
        fig_fold_psd(cases)
        copy_to_paper()


if __name__ == "__main__":
    main()

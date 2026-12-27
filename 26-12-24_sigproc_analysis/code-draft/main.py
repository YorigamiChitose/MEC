"""26-12-24 论文 §V-G-3)「数据采集与处理」的两张图与表 1。

process 阶段：读 ../ref/（由本目录 justfile 的 ref 配方从上游实验重新生成）
              → output/chain.json（图 1、图 2 与表 1 需要的全部数值）
              → output/table1.csv
plot   阶段：只读 output/chain.json → output/fig_chain.png、output/fig_artifact3.png

图 1 = 采集处理链四步（示例记录：26-11-15 小磁铁组中伪影显著且含被去尖峰点的片段）
图 2 = 三组同一比例尺的 4 周期原始信号（上）与 5 相位伪影模式（下）

口径
- fs = 75 Hz 为由心动周期反推的名义值，未独立标定；凡以 Hz 表述的频率均按此换算。
- 图 2 的数值必须与 26-12-20_analysis 的 analysis.json 逐位对齐（本脚本里有断言），
  正文引用的 3.8 / 15.7 / 4.0 与 1.62 / 12.02 / 3.61 因此可追溯到同一份数据。
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from scipy import signal
from scipy.io import loadmat

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "common" / "code" / "mec_ecg"))
import mec_ecg as E  # noqa: E402

REF = Path(__file__).resolve().parents[1] / "ref"
OUT = Path(__file__).resolve().parent / "output"
FS = E.FS          # 75.0 Hz，反推值
NQ = E.NQ          # 5 个采样点 = 一个伪影周期

# 示例记录取自小磁铁组（伪影最强），画图时的条件配色与全文一致
COLORS = dict(blank="#555555", small="#c0392b", plates="#1f6fd0")
GROUPS = [("blank", "空白对照", "mec20"), ("small", "小磁铁", "mec15"),
          ("plates", "平板磁铁", "mec21")]

# 图内标注全英文，图注仍为中文。
LABELS_EN = dict(blank="Blank (no field)", small="Single magnet", plates="Two plate magnets")


# ---------------------------------------------------------------- 字体（与论文一致：Times + 宋体）
def setup_fonts() -> list[str]:
    """注册 devShell 提供的西文（Times New Roman）与中文（思源宋体）字体，
    按具体字体名列表交给 matplotlib 逐字回退。"""
    def norm(s: str) -> str:
        return "".join(c for c in s.lower() if c.isalnum())

    def load(dirname: str | None, key: str) -> None:
        if not dirname:
            return
        for p in sorted(Path(dirname).rglob("*")):
            if p.suffix.lower() in {".ttf", ".otf", ".ttc"} and norm(key) in norm(p.name):
                fm.fontManager.addfont(str(p))   # .ttc 会把全部字面一起注册
                return

    load(os.environ.get("MEC_SERIF_LATIN_DIR"), "timesnewroman")
    load(os.environ.get("MEC_SERIF_CJK_DIR"), "sourcehanserif")
    have = {f.name for f in fm.fontManager.ttflist}
    fam = [f for f in ("Times New Roman", "Source Han Serif SC", "Source Han Serif")
           if f in have]
    if not fam:
        raise SystemExit("未找到西文/中文字体：需在 devShell 内运行（nix develop）")
    plt.rcParams.update({
        "font.family": fam,          # 具体字体名列表 → matplotlib 逐字回退（中文落到宋体）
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
        "grid.linewidth": 0.4,
        "grid.alpha": 0.25,
        "savefig.dpi": 300,
    })
    return fam


# ---------------------------------------------------------------- 输入
def read_metrics(day: str) -> list[dict]:
    with open(REF / day / "metrics.csv", newline="") as fh:
        return list(csv.DictReader(fh))


def pick_example() -> tuple[str, str, dict, int]:
    """示例片段的选择准则（固定、可复现，不做手工指定）：

    - 伪影可辨：art_p2p ≥ 5 码值；
    - 质量可用：逐搏相关 r ≥ 0.85；
    - 去尖峰确实起作用：被替换的点 1–8 个；
    - 不含饱和/大幅瞬变：|x − 中位| ≤ 70 码值，否则一个小尖峰会压平纵轴、盖住其余波形。

    满足者在三组（mec15 / mec21 / mec20）里取 r 最大者。
    """
    cands = []
    for day in ("mec15", "mec21", "mec20"):
        for r in read_metrics(day):
            if not r.get("r") or float(r["art_p2p"]) < 5.0 or float(r["r"]) < 0.85:
                continue
            x = load_seg(day, r["segment"])
            nb = int(np.sum(E.despike(x)[1]))
            if not 1 <= nb <= 8:
                continue
            if float(np.max(np.abs(x - np.median(x)))) > 70.0:
                continue
            cands.append((float(r["r"]), day, r, nb))
    if not cands:
        raise SystemExit("没有满足示例准则的片段；请检查 ref/ 是否已生成")
    cands.sort(key=lambda t: -t[0])
    score, day, row, nb = cands[0]
    return day, row["segment"], row, nb


def load_seg(day: str, seg: str) -> np.ndarray:
    return np.asarray(loadmat(REF / day / f"{seg}.mat")["p"], float).ravel()


def r3(a) -> list[float]:
    return [round(float(v), 3) for v in np.asarray(a, float).ravel()]


def r3_rows(a) -> list[list[float]]:
    return [r3(row) for row in np.asarray(a, float)]


# ---------------------------------------------------------------- process
def process_example() -> dict:
    """处理链示例：四步的中间量全部落盘，绘图阶段不再重算任何一步。"""
    day, seg, row, n_bad = pick_example()
    x = load_seg(day, seg)

    z, bad, pat = E.proc(x)                 # 去尖峰 → 去 fs/5 → MA5 → 低通
    y, _ = E.despike(x)                     # 仅为画"去尖峰后"的波形，与 proc 内部同一次确定性计算
    idx = np.arange(len(x))
    y_patfree = y - pat[idx % NQ]           # 顺序：先去尖峰、再扣伪影（未平滑），用于展示台阶被压平

    p, r2 = E.fundamental_period(z)
    pairs = E.onset_pairs(z)
    M, tm, sd, r = E.ensemble([z[u:v] for u, v in pairs])
    sel, score = E.best_run(r, n=int(min(4, len(r))))
    s, e = pairs[int(sel[0])][0], pairs[int(sel[-1])][1]
    zoom0 = int(s) + int(round(0.3 * p))
    zoom1 = zoom0 + int(round(0.9 * p))

    return dict(
        day=day, seg=seg, source=row.get("sources", ""),
        x=r3(x), y=r3(y), bad=[int(i) for i in np.flatnonzero(bad)],
        pat5=r3(pat), y_patfree=r3(y_patfree), z=r3(z),
        zoom=[zoom0, zoom1], span=[int(s), int(e)],
        pairs=[[int(u), int(v)] for u, v in pairs], sel=[int(i) for i in sel],
        M=r3_rows(M), tm=r3(tm), sd=r3(sd), npts=int(E.NPTS),
        p=round(float(p), 3), r2=round(float(r2), 3),
        r=round(float(np.median(r)), 3), p2p=round(float(np.ptp(tm)), 3),
        snr=round(float(tm.std() / ((M - tm).std() + 1e-9)), 3),
        art5_p2p=round(float(np.ptp(pat)), 3),
        spikes_pct=round(float(100 * np.mean(bad)), 3),
        n_bad=int(np.sum(bad)),
        fs=FS,
    )


def process_groups() -> list[dict]:
    """三组对照：4 周期原始窗口 + 5 相位伪影模式。

    输入取 ref/mecXX/best_segment.csv（与 26-12-20_analysis 完全相同的窗口），
    数值与 ref/analysis_ref.json 交叉校验，保证正文数字与图一一对应。
    """
    ref = json.loads((REF / "analysis_ref.json").read_text())
    by_key = {c["key"]: c for c in ref["cases"]}
    out = []
    for key, label, day in GROUPS:
        c = by_key[key]
        raw = np.genfromtxt(REF / day / "best_segment.csv", delimiter=",", names=True)
        raw = np.asarray(raw["raw_counts"], float)
        if len(raw) != len(c["raw"]):
            raise SystemExit(f"{key}: 窗口长度 {len(raw)} ≠ analysis.json {len(c['raw'])}")
        dev = float(np.max(np.abs(raw - np.asarray(c["raw"], float))))
        if dev > 5e-3:                       # analysis.json 里的 raw 只保留 3 位小数
            raise SystemExit(f"{key}: 原始窗口与 analysis.json 相差 {dev:.4f} 码值")
        # 伪影模式仍由原始码值按相位取中位（单点尖峰不进入中位，故不改动 3.8/15.7/4.0 这组数）；
        # 绘图用的曲线另做去尖峰，避免几个向下尖峰压平纵轴
        pat = E.patq(raw)
        if abs(float(np.ptp(pat)) - float(c["art5_p2p"])) > 5e-3:
            raise SystemExit(f"{key}: 伪影峰谷差与 analysis.json 不一致")
        dsp, bad = E.despike(raw)
        s, e = (int(v) for v in c["span"])
        out.append(dict(
            key=key, label=label, day=day, p=float(c["p"]), span=[s, e],
            raw4=r3(raw[s:e]), raw4_dsp=r3(dsp[s:e]), n_bad=int(np.sum(bad)),
            pat5=r3(pat),
            art5_p2p=round(float(np.ptp(pat)), 3), spec_15hz=float(c["spec_15hz"]),
            p2p_template=float(c["p2p_template"]), r=float(c["r"]), snr=float(c["snr"]),
        ))
    return out


def table1() -> list[dict]:
    """表 1 的全部行（正文不重复列参数）。"""
    return [
        dict(block="采集", param="每条记录点数", value="750", note="约 10 s"),
        dict(block="采集", param="采样率 fs", value="75 Hz", note="由心动周期反推，未独立标定"),
        dict(block="采集", param="ADC / 存储位宽", value="10 bit / 8 bit", note="码值 0–255，未作 µV 标定"),
        dict(block="采集", param="通道与电极", value="单通道差分，表面电极", note="贴前臂上表面，位置固定"),
        dict(block="采集", param="三组一致性", value="设备、电极位置、受试者相同", note="测量分属三个台次"),
        dict(block="整理", param="断段判据", value="相邻记录间隔 > 10 s", note=""),
        dict(block="整理", param="重复保存判据", value="去噪波形相关 ≥ 0.95", note="判为重复后取平均"),
        dict(block="整理", param="拼接判据", value="重叠 ≥ 100 点且逐点吻合 ≥ 0.95", note="容差 1 码值"),
        dict(block="处理", param="去尖峰", value="5 点中值 + MAD 阈值 12σ", note="阈值下限 10 码值"),
        dict(block="处理", param="去 fs/5 伪影", value="5 个采样相位取中位作加性偏置", note="逐片段估计"),
        dict(block="处理", param="平滑", value="5 点滑动平均", note="零点落在 fs/5 及其谐波"),
        dict(block="处理", param="低通", value="2 阶 Butterworth，截止 0.1 fs", note="零相位 filtfilt，≈7.5 Hz"),
        dict(block="定周期", param="基频搜索范围", value="50–100 点（0.75–1.5 Hz）", note="逐片段估计"),
        dict(block="定周期", param="周期判据", value="1–3 阶谐波拟合解释方差最大", note="不用 DFT 主峰或峰-峰间隔"),
        dict(block="定周期", param="心搏起点", value="−z 的谷，间隔 55–110 点", note="仅用于切搏"),
        dict(block="指标", param="相位分辨率", value="160 点/搏", note="互相关对齐后取中位模板"),
        dict(block="指标", param="SNR", value="std(中位模板) / std(残差)", note="残差 = 逐搏 − 模板"),
    ]


def stage_process(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    payload = dict(
        meta=dict(fs=FS, nq=NQ, note="由 main.py --stage process 生成；绘图只读此文件",
                  ref="ref/{mec15,mec20,mec21,analysis_ref.json}"),
        example=process_example(),
        groups=process_groups(),
    )
    (out / "chain.json").write_text(json.dumps(payload, ensure_ascii=False))
    rows = table1()
    with open(out / "table1.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["block", "param", "value", "note"])
        w.writeheader()
        w.writerows(rows)
    ex = payload["example"]
    print(f"example: {ex['seg']} ({ex['source']}) p={ex['p']} r={ex['r']} "
          f"p2p={ex['p2p']} art5={ex['art5_p2p']} spikes={ex['spikes_pct']}%")
    for g in payload["groups"]:
        print(f"{g['key']:>6}: p={g['p']:.2f} art5={g['art5_p2p']:.1f} "
              f"spec15={g['spec_15hz']:.2f} p2p={g['p2p_template']:.2f} r={g['r']:.3f}")
    print(f"written {out}/chain.json, {out}/table1.csv")


# ---------------------------------------------------------------- plot
def fig_chain(d: dict, out: Path) -> None:
    x, y = np.asarray(d["x"]), np.asarray(d["y"])   # x 为原始，y 为去尖峰后
    xp, z = np.asarray(d["y_patfree"]), np.asarray(d["z"])
    pat, bad = np.asarray(d["pat5"]), d["bad"]
    M, tm, sd = np.asarray(d["M"]), np.asarray(d["tm"]), np.asarray(d["sd"])
    s, e = d["span"]
    z0, z1 = d["zoom"]
    idx = np.arange(len(x))
    ph = np.linspace(0, 100, d["npts"])

    fig, axes = plt.subplots(4, 1, figsize=(3.45, 6.2),
                             gridspec_kw=dict(height_ratios=[1.0, 1.0, 1.05, 1.15],
                                              hspace=0.78))

    ax = axes[0]
    ax.plot(idx, x, lw=0.45, color="0.62", label="Raw")
    ax.plot(idx, y, lw=0.5, color=COLORS["small"], label="Despiked")
    if bad:
        ax.plot(bad, x[bad], "v", ms=3.0, mfc="none", mec="0.15", mew=0.7,
                label=f"Replaced points (n = {len(bad)})")
    ax.set_xlim(0, len(x))
    lo, hi = float(min(x.min(), y.min())), float(max(x.max(), y.max()))
    ax.set_ylim(lo - 0.08 * (hi - lo), hi + 0.08 * (hi - lo))
    ax.set_xlabel("Sample index")
    ax.set_ylabel("Normalized amplitude")
    ax.legend(fontsize=6, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3,
              frameon=False, handlelength=1.0, columnspacing=1.2,
              handletextpad=0.4, borderaxespad=0.15)
    ax.text(0.035, 0.90, "(a)", transform=ax.transAxes, fontsize=8,
            bbox=dict(fc="white", ec="none", pad=0.8, alpha=0.85))

    ax = axes[1]
    seg_x, seg_xp = y[z0:z1], xp[z0:z1]            # 灰：去尖峰后；红：再扣伪影
    kk = np.arange(z0, z1)
    for k in range(z0, z1 + 1):
        if (k - z0) % NQ == 0:
            ax.axvline(k, color="0.78", lw=0.4, zorder=0)
    ax.plot(kk, seg_x, lw=0.7, color="0.62", label="Despiked")
    ax.plot(kk, seg_xp, lw=0.9, color=COLORS["small"], label="After repeated-pattern removal")
    ax.set_xlim(z0, z1)
    lo, hi = float(min(seg_x.min(), seg_xp.min())), float(max(seg_x.max(), seg_xp.max()))
    ax.set_ylim(lo - 0.10 * (hi - lo), hi + 0.10 * (hi - lo))
    ax.set_xlabel("Sample index")
    ax.set_ylabel("Normalized amplitude")
    ax.legend(fontsize=6, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2,
              frameon=False, handlelength=1.0, columnspacing=1.2,
              handletextpad=0.4, borderaxespad=0.15)
    ax.text(0.035, 0.90, "(b)", transform=ax.transAxes, fontsize=8,
            bbox=dict(fc="white", ec="none", pad=0.8, alpha=0.85))

    ax = axes[2]
    ax.plot(idx[s:e], z[s:e], lw=0.9, color=COLORS["small"])
    for i in d["sel"]:
        ax.axvline(d["pairs"][i][0], color="0.15", lw=0.5, ls="--")
    ax.set_xlim(s, e)
    ax.set_xlabel("Sample index")
    ax.set_ylabel("Normalized amplitude")
    ax.text(0.035, 0.90, "(c)", transform=ax.transAxes, fontsize=8,
            bbox=dict(fc="white", ec="none", pad=0.8, alpha=0.85))

    ax = axes[3]
    for m in M:
        ax.plot(ph, m, lw=0.4, color="0.72")
    ax.fill_between(ph, tm - sd, tm + sd, color=COLORS["small"], alpha=0.15, lw=0)
    ax.plot(ph, tm, lw=1.6, color=COLORS["small"])
    ax.set_xlim(0, 100)
    ax.set_xlabel("Cardiac phase / %")
    ax.set_ylabel("Normalized amplitude")
    ax.text(0.035, 0.90, "(d)", transform=ax.transAxes, fontsize=8,
            bbox=dict(fc="white", ec="none", pad=0.8, alpha=0.85))
    ax.text(0.02, 0.05, f"r = {d['r']:.2f}, p = {d['p']:.1f} samples",
            transform=ax.transAxes, fontsize=6.5, ha="left")

    fig.savefig(out / "fig_chain.png", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print("written fig_chain.png")


def fig_artifact3(d: dict, out: Path) -> None:
    """三行（空白 / 小磁铁 / 平板）× 两列（4 个周期码值 | 5 个采样相位的伪影模式）。

    尺寸按双列排版的单栏宽设计（3.4 in ≈ 8.6 cm），两列各自共用纵轴，便于跨行比较。
    """
    groups = d["groups"]
    fig, axes = plt.subplots(3, 2, figsize=(3.4, 4.15),
                             gridspec_kw=dict(width_ratios=[1.0, 0.82],
                                              hspace=0.30, wspace=0.26))

    w_lo = min(min(g["raw4_dsp"]) for g in groups)
    w_hi = max(max(g["raw4_dsp"]) for g in groups)
    wr = w_hi - w_lo
    p_lo = min(min(g["pat5"]) for g in groups)
    p_hi = max(max(g["pat5"]) for g in groups)
    pr = p_hi - p_lo

    for i, g in enumerate(groups):
        ax = axes[i, 0]
        v = np.asarray(g["raw4_dsp"])
        t = np.arange(len(v)) / g["p"]
        for k in range(1, int(np.ceil(t[-1])) + 1):
            ax.axvline(k, color="0.85", lw=0.35, ls=":", zorder=0)
        ax.plot(t, v, lw=0.7, color=COLORS[g["key"]])
        ax.set_xlim(0, 4)
        ax.set_ylim(w_lo - 0.10 * wr, w_hi + 0.10 * wr)
        ax.set_title(LABELS_EN[g["key"]], fontsize=7, pad=2.5)
        if i == 2:
            ax.set_xlabel("Cardiac cycles", fontsize=7)
        if i == 0:
            ax.text(0.035, 0.86, "(a)", transform=ax.transAxes, fontsize=7.5,
                    bbox=dict(fc="white", ec="none", pad=0.7, alpha=0.85))

        ax = axes[i, 1]
        v = np.asarray(g["pat5"])
        k = np.arange(1, NQ + 1)
        ax.axhline(0, color="0.78", lw=0.35, zorder=0)
        ax.plot(k, v, lw=0.8, color=COLORS[g["key"]])
        ax.plot(k, v, "o", ms=2.2, mfc="white", mec=COLORS[g["key"]], mew=0.7)
        ax.set_xlim(0.6, NQ + 0.4)
        ax.set_ylim(p_lo - 0.16 * pr, p_hi + 0.16 * pr)
        ax.set_xticks(k)
        ax.set_xticklabels([str(int(v_)) for v_ in k], fontsize=6)
        if i == 2:
            ax.set_xlabel("Sample phase", fontsize=7)
        ax.text(0.94, 0.90, f"{g['art5_p2p']:.1f}", transform=ax.transAxes,
                fontsize=6, ha="right")
        if i == 0:
            ax.text(0.05, 0.86, "(b)", transform=ax.transAxes, fontsize=7.5,
                    bbox=dict(fc="white", ec="none", pad=0.7, alpha=0.85))

    for i in range(3):
        axes[i, 0].set_ylabel("Normalized amplitude", fontsize=7)

    fig.savefig(out / "fig_artifact3.png", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print("written fig_artifact3.png")


def stage_plot(out: Path) -> None:
    d = json.loads((out / "chain.json").read_text())
    fig_chain(d["example"], out)
    fig_artifact3(d, out)


# ---------------------------------------------------------------- 入口
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["all", "process", "plot"], default="all")
    ap.add_argument("--out", default=None, help="默认 ../code-draft/output")
    args = ap.parse_args()
    out = Path(args.out) if args.out else OUT
    setup_fonts()
    if args.stage in ("all", "process"):
        stage_process(out)
    if args.stage in ("all", "plot"):
        stage_plot(out)


if __name__ == "__main__":
    main()

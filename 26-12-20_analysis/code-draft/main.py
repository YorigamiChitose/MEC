"""三组对照分析：空白（无磁场）/ 小磁铁 / 平板磁铁。

对每组"最好的信号段"输出三张单独图：
  1) 4 个周期的原始信号      2) 归一到 1 个周期（相位模板）      3) 频域
并给出周期、峰谷差、电极附近场强、SNR（按"搏动即血流信号"的假设）、以及伪影/噪声分解。

输入：../ref/（justfile 的 ref 配方生成）
  mec20=26-12-20 空白、mec15=26-11-15 小磁铁、mec21=26-11-21 平板
  mag_small / mag_plates = 两次磁场分布（用于电极处场强）
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "common" / "code" / "mec_ecg"))
import mec_ecg as E  # noqa: E402

REF = Path(__file__).resolve().parents[1] / "ref"
OUT = Path(__file__).resolve().parent / "output"
FS = 125.0         # 采样率（Hz，已确认）
R_ARM = 2.0
SKIN_GAP = 0.2
MAGNET_H = 1.0
ELECTRODE_GAP = 0.1

def setup_chinese_font():
    """用 devShell 提供的文泉驿微米黑（MEC_CJK_FONT）渲染中文图注。"""
    import os
    path = os.environ.get("MEC_CJK_FONT")
    if path and Path(path).exists():
        fm.fontManager.addfont(path)
        name = fm.FontProperties(fname=path).get_name()
        plt.rcParams["font.sans-serif"] = [name]
    plt.rcParams["axes.unicode_minus"] = False


CASES = [
    dict(key="blank",  dir="mec20", label="空白（无磁场）", color="#555555"),
    dict(key="small",  dir="mec15", label="小磁铁",         color="#c0392b"),
    dict(key="plates", dir="mec21", label="平板磁铁",       color="#1f6fd0"),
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
    art_fs5 = float(np.sqrt(pxx[np.argmin(np.abs(f - FS / 5.0))]))
    # 严格的 4 个周期：从第一个搏动起点起，长度 = 4p（不依赖检出了几个搏动）
    s0 = int(pairs[0][0])
    span = (s0, min(len(raw), s0 + int(round(4 * p))))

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
        spec_peak_hz=float(pk), fs5_line_amp=float(art_fs5),
        **field_at_electrode(case),
    )


def pick_three_consecutive(raw_dir):
    """在小磁铁（26-11-15）的逐条记录里，挑 3 条**连续**且质量最好的记录。

    质量 = 逐搏相关 r（越高越好），并排除 fs/5 伪影偏大的记录（> 中位数）。
    返回按时间排序的 3 条记录的绘图数据。
    """
    import scipy.io as sio
    files = sorted(Path(raw_dir).glob("rec*.mat"))
    stats = []
    for f in files:
        x = sio.loadmat(f)["p"].ravel().astype(float)
        if E.is_ramp(x):
            continue
        z, _, _ = E.proc(x)
        p, _ = E.fundamental_period(z)
        pairs = E.onset_pairs(z)
        if len(pairs) < 3:
            continue
        M = np.array([np.interp(np.linspace(0, 1, 100), np.linspace(0, 1, v - u), z[u:v])
                      for u, v in pairs])
        tm = np.median(M, axis=0)
        r = float(np.median([np.corrcoef(m, tm)[0, 1] for m in M]))
        art = float(np.ptp(E.patq(x)))
        spike = float(np.max(np.abs(x - np.median(x))))     # 最大单点偏离
        stats.append(dict(rec=f.name, x=x, z=z, p=p, r=r, art=art, spike=spike))

    # 只排除"有离谱单点尖峰"的记录；其余按逐搏相关 r 排序取最优的连续三条
    ok = [s for s in stats if s["spike"] <= 60.0]
    best = None
    for i in range(len(ok) - 2):
        trio = ok[i:i + 3]
        # 必须时间上连续（记录编号相邻）
        idx = [int(s["rec"][3:5]) for s in trio]
        if idx[1] - idx[0] != 1 or idx[2] - idx[1] != 1:
            continue
        sc = float(np.mean([s["r"] for s in trio]))
        if best is None or sc > best[0]:
            best = (sc, trio)
    if best is None:
        return []
    return [dict(rec=s["rec"], p=s["p"], r=s["r"], art5_p2p=s["art"],
                 raw=[round(float(v), 2) for v in s["x"]],
                 proc=[round(float(v), 2) for v in s["z"]]) for s in best[1]]


SCALARS = ["key", "label", "color", "beats", "p", "period_s", "hr_bpm", "p2p_template",
           "p2p_raw4", "p2p_proc4", "r", "snr", "noise_floor", "art5_p2p", "spikes_pct",
           "drift_std", "spec_peak_hz", "fs5_line_amp", "B_electrode", "B_skin", "B_1cm"]


def to_jsonable(a):
    """处理结果 → 纯 JSON（绘图所需的一切都在这里，绘图阶段不再重算）。"""
    d = {k: (round(a[k], 4) if isinstance(a[k], float) else a[k]) for k in SCALARS}
    d["span"] = [int(a["span"][0]), int(a["span"][1])]
    d["pairs"] = [[int(u), int(v)] for u, v in a["pairs"]]
    d["raw"] = [round(float(v), 3) for v in a["raw"]]
    d["M"] = [[round(float(v), 3) for v in row] for row in a["M"]]
    d["tm"] = [round(float(v), 3) for v in a["tm"]]
    return d


def from_jsonable(d):
    out = dict(d)
    out["raw"] = np.asarray(d["raw"], dtype=float)
    out["M"] = np.asarray(d["M"], dtype=float)
    out["tm"] = np.asarray(d["tm"], dtype=float)
    out["pairs"] = [tuple(p) for p in d["pairs"]]
    out["span"] = tuple(d["span"])
    return out


# ---------------------------------------------------------------- 图 1：4 周期原始信号
def fig_raw4(a, lim):
    s, e = a["span"]
    t = (np.arange(s, e) - s) / a["p"]          # 以周期为单位：0 → 4
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    ax.plot(t, a["raw"][s:e], lw=0.9, color=a["color"])
    for u, v in a["pairs"]:
        if s <= u < e:
            ax.axvline((u - s) / a["p"], color="0.6", lw=0.7, ls=":")
    ax.set_xlim(0, 4)
    ax.set_ylim(lim["raw_y"])
    ax.set_xticks([0, 1, 2, 3, 4])
    ax.set_xlabel("心动周期数（1 = 一个周期，p ≈ "
                  f"{a['p'] * 1000 / FS:.0f} ms @ fs={FS:.0f} Hz）")
    ax.set_ylabel("原始 ADC 码值")
    ax.set_title(f"{a['label']}：连续 4 个周期的原始信号", fontsize=10)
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
    ax.plot(ph, a["tm"], lw=2.2, color=a["color"], label="中位搏动（模板）")
    ax.set_ylim(lim["fold_y"])
    ax.set_xlabel("心动相位 / %")
    ax.set_ylabel("处理后码值")
    ax.set_title(f"{a['label']}：归一到 1 个周期（共 {a['beats']} 搏）", fontsize=10)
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
    band = (f > 0.2) & (f <= 40)
    fig, ax = plt.subplots(figsize=(7.4, 3.8))
    ax.semilogx(f[band], np.sqrt(pxx[band]), lw=0.9, color=a["color"])
    ax.axvline(FS / 5.0, color="0.4", lw=0.8, ls="--")
    ax.text(FS / 5.0 + 0.4, ax.get_ylim()[1] * 0.55, f"{FS / 5:.0f} Hz（fs/5）", fontsize=7.5, color="0.35")
    ax.set_xlim(lim["psd_x"][0], lim["psd_x"][1])
    ax.set_ylim(0, lim["psd_y"])
    ax.set_xlabel("频率 / Hz")
    ax.set_ylabel("幅度（a.u.）")
    ax.set_title(f"{a['label']}：原始信号频谱", fontsize=10)
    ax.grid(alpha=0.3, which="both")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / f"psd_{a['key']}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- 图 4：噪声成分汇总
def fig_noise(rows):
    keys = [("art5_p2p", "fs/5 伪影峰峰值"), ("noise_floor", "残差标准差"),
            ("drift_std", "基线漂移标准差")]
    labels = [r["label"].split("（")[0] for r in rows]
    x = np.arange(len(rows))
    w = 0.26
    fig, ax = plt.subplots(figsize=(7.6, 3.8))
    for i, (k, name) in enumerate(keys):
        vals = [r[k] for r in rows]
        ax.bar(x + (i - 1) * w, vals, w, label=name)
        for xi, v in zip(x + (i - 1) * w, vals):
            ax.text(xi, v + max(vals) * 0.02, f"{v:.1f}", ha="center", fontsize=7)
    ax.set_xticks(x, labels)
    ax.set_ylabel("码值")
    ax.set_title("三组的伪影 / 噪声预算", fontsize=10)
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
        sel = (f > 0.2) & (f <= 40)
        psd_hi = max(psd_hi, float(np.sqrt(pxx[sel]).max()))
    return dict(
        raw_y=(raw_lo - pad, raw_hi + pad),
        fold_y=(fold_lo - fpad, fold_hi + fpad),
        psd_x=(0.2, 40.0), psd_y=psd_hi * 1.05,
    )


def stage_process(json_path):
    """阶段 1：读 ref/ → 算指标与模板 → 写 JSON（重活都在这里）。"""
    rows = [analyse(case) for case in CASES]
    payload = dict(
        meta=dict(source="ref/{mec20,mec15,mec21,mag_small,mag_plates}", fs=FS,
                  note="由 main.py --stage process 生成；绘图只读此文件"),
        cases=[to_jsonable(a) for a in rows],
        small_three=pick_three_consecutive(REF / "mec15_raw"),
    )
    json_path.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n")

    cols = [c for c in SCALARS] + ["B_1cm"]
    with open(OUT / "cases.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows([{k: r[k] for k in cols if k in r} for r in payload["cases"]])

    print(f"{'case':<8}{'p':>7}{'HR':>7}{'tmpl p2p':>10}{'raw4 p2p':>10}{'r':>6}{'SNR':>7}"
          f"{'art5':>7}{'spk%':>7}{'drift':>7}{'B_el':>8}")
    for r in payload["cases"]:
        print(f"{r['key']:<8}{r['p']:>7.1f}{r['hr_bpm']:>7.1f}{r['p2p_template']:>10.1f}"
              f"{r['p2p_raw4']:>10.1f}{r['r']:>6.2f}{r['snr']:>7.2f}{r['art5_p2p']:>7.1f}"
              f"{r['spikes_pct']:>7.2f}{r['drift_std']:>7.1f}{r['B_electrode']:>8.1f}")
    print(f"wrote {json_path} and cases.csv")
    return payload


def fig_three(payload, field="proc", fname="small_three.png", color="#c0392b"):
    """小磁铁 3 条连续记录的上下排布对比：只画曲线，不加任何文字。

    field="proc" 画处理后信号，field="raw" 画同一批记录的原始信号（图面格式完全一致）。
    """
    trio = payload.get("small_three") or []
    if not trio:
        return
    lo = min(min(t[field]) for t in trio)
    hi = max(max(t[field]) for t in trio)
    pad = 0.08 * (hi - lo)
    fig, axes = plt.subplots(3, 1, figsize=(7.4, 5.6), sharex=True, sharey=True)
    for ax, t3 in zip(axes, trio):
        y = np.asarray(t3[field])
        ax.plot(np.arange(len(y)) / FS, y, lw=1.3, color=color)
        ax.set_ylim(lo - pad, hi + pad)
        ax.tick_params(labelsize=8)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    fig.subplots_adjust(hspace=0.12)
    fig.savefig(OUT / fname, dpi=300, bbox_inches="tight")
    plt.close(fig)


def stage_plot(payload):
    """阶段 2：只读 JSON → 出 10 张图（不再计算任何指标）。"""
    rows = [from_jsonable(d) for d in payload["cases"]]
    lim = shared_limits(rows)
    for a in rows:
        fig_raw4(a, lim)
        fig_fold(a, lim)
        fig_psd(a, lim)
    fig_noise(rows)
    fig_three(payload, field="proc", fname="small_three.png", color="#c0392b")
    fig_three(payload, field="raw", fname="small_three_raw.png", color="#c0392b")   # 与处理后那版完全同格式
    print(f"wrote {OUT}/ (9 组图 + noise_budget.png + small_three.png + small_three_raw.png)")


def main():
    ap = argparse.ArgumentParser(description="三组对照：处理与绘图分离")
    ap.add_argument("--stage", choices=["all", "process", "plot"], default="all",
                    help="process=算指标并写 JSON；plot=只读 JSON 出图；all=先算后画")
    ap.add_argument("--json", default=None, help="默认 ../code-draft/output/analysis.json")
    args = ap.parse_args()

    setup_chinese_font()
    OUT.mkdir(parents=True, exist_ok=True)
    json_path = Path(args.json) if args.json else OUT / "analysis.json"

    if args.stage in ("process", "all"):
        payload = stage_process(json_path)
    else:
        if not json_path.exists():
            raise SystemExit(f"{json_path} 不存在，先跑 --stage process")
        payload = json.loads(json_path.read_text())
        print(f"reuse {json_path}（未重算）")
    if args.stage in ("plot", "all"):
        stage_plot(payload)


if __name__ == "__main__":
    main()

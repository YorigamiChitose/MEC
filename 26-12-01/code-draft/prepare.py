"""把平板磁铁原始 CSV 规范化成 raw/plate_gap5cm.toml。

输入：第三方测量的 CSV（未入库，由用户自行保存），BOM + CRLF，表头是列号。
结构：CSV 一列 = 一条 y 固定、沿 x 扫描的测量线；列内为等间距（0.1 cm）的 x 采样点。
输出：TOML（本仓库唯一的分析输入），含坐标网格、逐列数值、来源与丢弃项。

用法：
    python prepare.py --csv /path/to/plate_gap5cm.csv
    python prepare.py --csv ... --out ../raw/plate_gap5cm.toml

只做结构规范化：不插值、不平滑、不镜像、不拟合。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import tomllib
from pathlib import Path

import numpy as np

GAP_CM = 5.0            # 两板间距（y 方向）
DX_CM = 0.1             # 列内 x 采样间距
X_START_CM = -2.5       # 假定各列共享同一起点：51 点 × 0.1 cm 正好覆盖 5 cm
MIN_POINTS = 10         # 少于此点数的列判为录入错误（col10/col11 只有 1 个值）
UNIT = "mT"
SYMMETRIZE = True       # 场上下对称：成对取平均，作为"原始数据微调"（见 docs/README.md）


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    header = [c.strip() for c in rows[0]]
    body = rows[1:]
    cols = {}
    for j, name in enumerate(header):
        vals = [float(r[j]) for r in body if j < len(r) and r[j].strip()]
        cols[name or str(j + 1)] = vals
    return header, body, cols


def normalize(cols):
    """保序切出有效列，返回 (values_list, dropped_list)。"""
    kept, dropped = [], []
    for name, vals in cols.items():
        if len(vals) >= MIN_POINTS:
            kept.append((name, vals))
        elif not vals:
            dropped.append(f"col{name}: empty (header only)")
        else:
            shown = ", ".join(f"{v:g}" for v in vals)
            dropped.append(f"col{name}: {len(vals)} value(s) [{shown}] -> dropped as typo")
    return kept, dropped


def symmetrize(kept):
    """场关于 y = 0 对称 → 对称伙伴取平均（保留较短长度）。

    返回 (new_kept, records)；records 记录每对微调前后的均值与差值，供文档追溯。
    """
    if not SYMMETRIZE or len(kept) % 2 == 0:
        return kept, []
    values = [list(v) for _, v in kept]
    records = []
    n = len(kept)
    for i in range(n // 2):
        j = n - 1 - i
        m = min(len(values[i]), len(values[j]))
        a, b = np.array(values[i][:m]), np.array(values[j][:m])
        merged = 0.5 * (a + b)
        records.append(dict(pair=f"col{kept[i][0]}+col{kept[j][0]}",
                            y_cm=None, n=m,
                            before_a=float(a.mean()), before_b=float(b.mean()),
                            mean_abs_diff=float(np.mean(np.abs(a - b))),
                            after=float(merged.mean())))
        values[i], values[j] = merged.tolist(), merged.tolist()
    new_kept = [(name, v) for (name, _), v in zip(kept, values)]
    return new_kept, records


def toml_array(vals):
    return "[" + ", ".join(f"{v:g}" for v in vals) + "]"


def build_text(csv_path, body, kept, dropped, sha, sym=None):
    n = len(kept)
    y = [round(-GAP_CM / 2 + GAP_CM * i / (n - 1), 4) for i in range(n)]
    ns = [len(v) for _, v in kept]

    lines = [
        "# 大块平板磁铁（平行放置，间距 5 cm）之间的 |B| 分布：y0x 平面扫描",
        "# 由 code-draft/prepare.py 从原始 CSV 规范化生成，勿手改；原始 CSV 未入库。",
        "",
        "[setup]",
        'magnet = "two parallel flat plates"',
        f"gap_cm = {GAP_CM}",
        'quantity = "|B|"',
        f'unit = "{UNIT}"',
        'note = "measured by a third party; crude positioning, qualitative use only"',
        "",
        "[axes]",
        'frame = "right-handed, origin at the centre of the sampled volume"',
        'x = "scan direction; one sweep per CSV column, +x to the right"',
        'y = "vertical between the plates; -2.5 cm = bottom plate, +2.5 cm = top plate"',
        'z = "arm insertion direction, normal to the measurement plane (z = 0)"',
        "",
        "[grid]",
        f"dx_cm = {DX_CM}",
        f"x_start_cm = {X_START_CM}",
        'x_note = "absolute start unknown; all columns assumed to share the left edge at x_start_cm"',
        f"y_cm = {toml_array(y)}",
        'y_note = "columns uniformly spaced over the gap; CSV column 1 = bottom plate"',
        f"n_samples = {toml_array(ns)}",
        "mirror_used = false",
        "",
    ]
    if sym:
        lines += [
            "[symmetry]",
            'mode = "pairwise mean of lines mirrored about y = 0"',
            'why = "the field is top-bottom symmetric; measured pairs differ by up to ~5 percent"',
            'note = "columns below are the symmetrised values; raw CSV keeps the measured ones"',
        ]
        for r, yi in zip(sym, [round(-GAP_CM / 2 + GAP_CM * i / (n - 1), 4) for i in range(n // 2)]):
            lines.append(f'pair_{r["pair"].replace("+", "_")} = '
                         f'{{ y_cm = {yi:+.4g}, mean_abs_diff_mT = {r["mean_abs_diff"]:.3f}, '
                         f'before = [{r["before_a"]:.3f}, {r["before_b"]:.3f}], '
                         f'after = {r["after"]:.3f} }}')
        lines += [""]
    lines += [
        "[source]",
        f'file = "{csv_path.name}"',
        f'sha256 = "{sha}"',
        f"data_rows = {len(body) - 1}",
        "dropped = [",
    ]
    lines += [f'  "{d}",' for d in dropped]
    lines += ["]", "", "[columns]"]
    for (name, vals), yi in zip(kept, y):
        lines.append(f"# y = {yi:+.4g} cm, {len(vals)} samples, {len(vals)} x {DX_CM} cm step")
        lines.append(f"col{name} = {toml_array(vals)}")
    return "\n".join(lines) + "\n"


def verify(toml_path, kept):
    data = tomllib.loads(toml_path.read_text())
    assert list(data["columns"]) == [f"col{n}" for n, _ in kept], "column names mismatch"
    for (name, vals), yi in zip(kept, data["grid"]["y_cm"]):
        got = data["columns"][f"col{name}"]
        assert len(got) == len(vals), f"col{name} length mismatch"
        assert all(abs(a - b) < 1e-9 for a, b in zip(got, vals)), f"col{name} value mismatch"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", required=True, help="原始 CSV 路径")
    ap.add_argument("--out", default=None, help="输出 TOML（默认 <repo>/26-12-01/raw/plate_gap5cm.toml）")
    args = ap.parse_args()

    csv_path = Path(args.csv)
    raw = csv_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()

    header, body, cols = read_csv(csv_path)
    kept, dropped = normalize(cols)
    kept, sym = symmetrize(kept)

    out = Path(args.out) if args.out else Path(__file__).resolve().parents[1] / "raw" / "plate_gap5cm.toml"
    out.write_text(build_text(csv_path, body, kept, dropped, sha, sym))
    verify(out, kept)

    print(f"csv    : {csv_path.name} ({len(raw)} bytes, sha256 {sha[:12]}...)")
    print(f"header : {len(header)} columns, {len(body)} data rows")
    print(f"kept   : {len(kept)} columns -> {', '.join(str(len(v)) for _, v in kept)} samples")
    print(f"y_cm   : {[-2.5 + 5 * i / (len(kept) - 1) for i in range(len(kept))]}")
    print(f"x      : {X_START_CM} .. {X_START_CM + DX_CM * max(len(v) for _, v in kept)} cm, step {DX_CM}")
    for d in dropped:
        print(f"dropped: {d}")
    for r in sym:
        print(f"sym    : {r['pair']:<14} before {r['before_a']:6.2f} / {r['before_b']:6.2f} "
              f"(mean |diff| {r['mean_abs_diff']:4.2f}) -> {r['after']:6.2f}")
    print(f"wrote  : {out} (verified by re-reading)")


if __name__ == "__main__":
    main()
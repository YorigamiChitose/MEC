"""26-12-01 平板磁铁 |B| 分布的入口。

当前只做数据检查：读 raw/plate_gap5cm.toml，输出坐标网格与逐线统计到
code-draft/output/summary.csv。拟合（样条/模型）是下一步工作，不在本文件里。
"""

from __future__ import annotations

import argparse
import csv
import tomllib
from pathlib import Path

import numpy as np


def load(path):
    with open(path, "rb") as fh:
        cfg = tomllib.load(fh)
    return cfg


def main():
    ap = argparse.ArgumentParser(description="平板磁铁 |B| 分布数据检查")
    ap.add_argument("--data", default=None, help="默认 ../raw/plate_gap5cm.toml")
    ap.add_argument("--out", default=None, help="默认 ../code-draft/output/")
    args = ap.parse_args()

    here = Path(__file__).resolve()
    data = Path(args.data) if args.data else here.parents[1] / "raw" / "plate_gap5cm.toml"
    out = Path(args.out) if args.out else here.parent / "output"
    out.mkdir(parents=True, exist_ok=True)

    cfg = load(data)
    grid = cfg["grid"]
    y = np.asarray(grid["y_cm"], dtype=float)
    dx, x0 = float(grid["dx_cm"]), float(grid["x_start_cm"])

    rows = []
    for name, vals in cfg["columns"].items():
        v = np.asarray(vals, dtype=float)
        x = x0 + dx * np.arange(len(v))
        rows.append(dict(line=name, y_cm=float(y[int(name[3:]) - 1]),
                         n=len(v), x_min=float(x[0]), x_max=float(x[-1]),
                         b_mean=float(v.mean()), b_std=float(v.std()),
                         b_min=float(v.min()), b_max=float(v.max())))

    with open(out / "summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})

    print(f"data: {data.name} | unit={cfg['setup']['unit']} | gap={cfg['setup']['gap_cm']} cm "
          f"| {len(rows)} scan lines over y in [{y.min():+.3g}, {y.max():+.3g}] cm")
    print(f"x   : {x0:+.2f} .. {x0 + dx * max(r['n'] - 1 for r in rows):+.2f} cm, step {dx} cm")
    print(f"{'line':>5} {'y/cm':>7} {'n':>4} {'|B| mean':>9} {'std':>6} {'min':>7} {'max':>7}")
    for r in rows:
        print(f"{r['line']:>5} {r['y_cm']:+7.3f} {r['n']:4d} {r['b_mean']:9.2f} "
              f"{r['b_std']:6.2f} {r['b_min']:7.2f} {r['b_max']:7.2f}")
    print(f"wrote {out / 'summary.csv'}")


if __name__ == "__main__":
    main()
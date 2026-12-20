"""最简处理流程入口：读 raw/recNN.mat，输出指标与展示图。

处理逻辑在 common/code/mec_ecg/mec_ecg.py（与磁铁场拟合互不相干）。
默认输出到本目录 output/；`--out` 可指向别处（analysis 实验的 ref/）。
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "common" / "code" / "mec_ecg"))

import mec_ecg  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="MEC 记录 → 片段 + 指标 + 图")
    ap.add_argument("--out", default=None, help="输出目录（默认 <day>/code-draft/output）")
    args = ap.parse_args()
    mec_ecg.run_day(Path(__file__).resolve().parents[1], args.out)


if __name__ == "__main__":
    main()

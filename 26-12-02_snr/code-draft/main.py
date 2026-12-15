"""26-12-02_snr：提升 MEC 信号信噪比的分析实验（骨架）。

输入：../ref/（由 justfile 的 ref 配方从各实验重新生成），含
  mec15 / mec21 / mec12 的最优段与指标、两幅磁场分布。
当前只搭骨架，具体方案待定。
"""

from __future__ import annotations

from pathlib import Path

REF = Path(__file__).resolve().parents[1] / "ref"
OUT = Path(__file__).resolve().parent / "output"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    needed = [
        REF / "mec15" / "best_segment.csv",
        REF / "mec21" / "best_segment.csv",
        REF / "mec12" / "best_segment.csv",
    ]
    missing = [p for p in needed if not p.exists()]
    print(f"ref ready: {not missing}  (missing {len(missing)})")
    print("TODO: 方案待定（见 docs/README.md）")


if __name__ == "__main__":
    main()

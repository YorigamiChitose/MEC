"""最简处理流程入口：读 raw/*.mat，输出指标与展示图到 code-draft/output/。

处理逻辑在 common/code/mec_ecg/mec_ecg.py（与 26-12-02 的磁场拟合互不相干）。
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "common" / "code" / "mec_ecg"))

import mec_ecg  # noqa: E402

if __name__ == "__main__":
    mec_ecg.run_day(Path(__file__).resolve().parents[1])

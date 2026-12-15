# 两篇参考文献与采集设备对比

> 文本提取结果在本目录 `ref/papers/*.txt`（不入库，需重新提取，见 §4）。

## 1. 文献清单

| 文件（`raw/refs/`） | 出处 | 页数 | sha256 |
| --- | --- | --- | --- |
| `tmag_2026_nonuniform_em_flowmeter.pdf` | Yan et al., *Noninvasive Blood Flow Measurement Using Electromagnetic Method Under Nonuniform Magnetic Fields*, IEEE Trans. Magn. 62(2), 5100111, 2026 | 11 | `fe71de5d…13c8b53` |
| `thesis_hesichen_em_flow.pdf` | 何思辰，《均匀场磁电耦合血流成像方法研究》，硕士学位论文，2026 | 102 | `2b2c3b89…d30ac1fab2b` |

两篇的关系：TMAG 是"小圆柱磁铁 + 皮肤电极 + 非均匀场修正"的**理论+仿体**工作；
学位论文是"两块大平板磁铁构成均匀场 + 8 电极阵列 + EIT/MEC 双模"的**系统+成像**工作。
**前者接近你的小磁铁组，后者与你平板组的磁源同构（两块 150×100×10 mm、间距 50 mm）。**

## 2. 采集设备对比

| 环节 | TMAG 2026 | 学位论文（UF-MEC） | 你现用装置 |
| --- | --- | --- | --- |
| 磁源 | N52 圆柱 Ø8×5 mm，贴皮肤，血管中心 B₀ = 0.126 T | 两块 NdFeB 150×100×10 mm，间距 50 mm（≈ 你的 10×20 cm / 5 cm） | 小磁铁 1×2×2 cm；平板 10×20 cm、间隙 5 cm |
| 电极 | 2 个 2 mm 方块，**对称、间距 6–8 mm（≈2d）** | **8 电极半环开放式阵列**，只贴上表面；EIT 与 MEC 分时复用 | 小磁铁：接触电极（s≈0）；平板：上表面电极，间距未控 |
| 模拟前端 | ADS1299 内置低噪声 PGA（输入噪声 1 µV，CMRR −110 dB） | 分立链路：RFI 差分低通（差模 518 Hz / 共模 23.4 kHz）→ INA828（7 nV/√Hz，G≈9.9）→ OPA2188 反相 ×100 + 伺服环高通 1.94 Hz → 双 T 工频陷波 → RLD（CMRR≈150 dB） | 未见前端放大/滤波环节 |
| ADC | 24 bit ΔΣ，250 SPS | MEC 通道：**Arduino Uno 片上 10 bit SAR**；EIT 通道：CPLD 同步的多通道 ADC + FIFO | **8 bit（0–255）** |
| 采样率 | 250 SPS（对 ~1 Hz 信号过采样 250×） | Arduino ADC 上限约 10 kSPS，实际多通道串行采样更低 | **~75 Hz**（由心动周期反推） |
| 数据链路 | 数字滤波 → 蓝牙 → PC | ESP32-C3 Wi-Fi + CPLD 时序 → MATLAB | 手持仪表"点击保存 750 点" |
| 参考通道 | Hall 流量计 + 压力传感器 | 压力/转速可推算（泵转速 240/480 rpm 对应 12.5/23.4 Hz） | 无 |
| 信号量级 | **100–140 µV** | 10-bit 计数值：空转 <1，240 rpm 幅度 16.7，480 rpm 27.8 | 模板 p2p ≈20 counts（8-bit） |
| 主要噪声源 | 非均匀场引起的系统偏差（已用 ξ=1.29 修正） | 工频、RFI、电极极化漂移（用陷波/RLD/伺服高通压制） | **15 Hz（fs/5）设备伪影 ≈10 counts**、ECG、接触噪声 |

## 3. 三条与"提升 SNR"直接相关的差别

1. **量化台阶差 8–16 bit**：你的信号约占 ADC 的 8 %（20/255），24 bit 方案里信号能占满量程的绝大部分；
   8 bit 的量化信噪比在 p2p≈20 counts 时只有约 31 dB，前端放大不够时这就是硬上限。
2. **带宽与伪影**：你 75 SPS 采样，15 Hz 伪影落在 Nyquist 内且**与采样时钟锁相**，
   模拟滤波拿它没办法，只能靠"相位模式扣除/陷波/锁相平均"这类相干手段——这正是本实验要验证的方向。
3. **共模抑制**：两篇文献分别用 −110 dB 的 AFE 与 RLD（≈150 dB）压 ECG/工频；
   你的装置没有可查的共模设计，而人体 ECG 约 1 mV、比流动信号大 20–30 倍。

## 4. 重新提取文本

```bash
nix shell nixpkgs#poppler-utils -c \
  pdftotext -layout 26-12-02_snr/raw/refs/tmag_2026_nonuniform_em_flowmeter.pdf \
  26-12-02_snr/ref/papers/tmag_2026.txt
nix shell nixpkgs#poppler-utils -c \
  pdftotext -layout 26-12-02_snr/raw/refs/thesis_hesichen_em_flow.pdf \
  26-12-02_snr/ref/papers/thesis.txt
```

## 5. 变更记录

- 26-12-02：两篇文献入库（重命名为 ASCII 路径、设只读）并提取文本；完成上表的采集链路对比。

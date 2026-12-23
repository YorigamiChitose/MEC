# 26-12-23 论文 section「人体 MEC 信号测量实验」（Typst）

## 目标

为论文《基于 EIT 电导率先验的磁电耦合血流成像系统》撰写实验章节中的
**V-G 人体 MEC 信号测量**一节：给出三组磁场条件（小磁铁 / 平板 / 空白对照）下的
人体测量配置、处理流程、结果与讨论。本轮只产出该 section，不产生新实验数据。

## 数据与输入

- 论文草稿：`../raw/refs/mec_paper_draft.pdf`（用户提供，只读入库）
- 草稿文本：`../ref/papers/draft.txt`（pdftotext 提取，不入库）
- 图：`../ref/figures/`（由 `just run 26-12-23` 从分析实验复制，不入库）
  - `fig1_space_small.png`、`fig2_space_plates.png` ← `26-12-02_analysis`
  - `raw4_*`、`fold_*`、`noise_budget.png` ← `26-12-20_analysis`
- 实验来源：`26-11-15`（小磁铁）、`26-11-21`（平板）、`26-12-20`（空白对照）

## 方法

Typst 排版（`docs/paper/main.typ`），中文字体用 devShell 提供的文泉驿微米黑
（`MEC_CJK_FONT`）。章节结构：

| 小节 | 内容 |
| --- | --- |
| G.1 | 受试者、体位、电极与三种磁场条件 |
| G.2 | 数据采集与离线处理链、SNR 定义与口径 |
| G.3 | 三种条件下的结果（表 1 + 原始信号 + 相位折叠） |
| G.4 | 伪影与噪声分解（`noise_budget`） |
| G.5 | 与仿体实验的对比 |
| G.6 | 局限性与改进方向 |

## 参数与环境

- 环境：`nix develop`（`flake.nix` 提供 python/uv/just/typst/字体）
- 无随机性

## 复现

```bash
just sync
just run 26-12-23                        # 取图 + 编译 → ref/out/section.pdf
just -f 26-12-23/justfile build          # 只编译（图已在 ref/figures）
just -f 26-12-23/justfile figs           # 只取图
just clean 26-12-23                      # 清 ref/
```

## 结果

- 编译产物：`../ref/out/section.pdf`（约 3 页：正文 + 1 表 + 4 图）
- 关键结论（草稿口径）：
  1. 空白对照（无磁场）仍存在准周期成分（模板峰谷差 5.4 counts，r = 0.85），说明人体测量
     混有场无关来源；
  2. 平板组幅度与空白接近（6.7 vs 5.4），扣除基线后场相关成分约 1.3 counts；
     小磁铁组 18.6 counts，扣除后约 13.2 counts，相差一个数量级；
  3. fs/5 伪影在空白 3.8、平板 4.0、小磁铁 15.7 counts → 该伪影部分与磁场相关；
  4. 人体 SNR 2.67（约 8.5 dB）远低于仿体链路测试的 39.2 dB，差距来自场强/深度、
     场无关干扰与 8 位量化。

## 待办

- 图 1（场分布）来自 `26-12-02_analysis`，图内坐标轴仍为英文，与其余中文图不一致，待统一；
- 表 1 的数值需在数据复核后与 `26-12-20_analysis/code-draft/output/cases.csv` 对齐；
- 本 section 的参考文献编号、与 §IV/V 其它小节的交叉引用需在并入全文时补；
- 采样率（≈75 Hz）仍为反推值，若后续标定需同步修改 §G.1 与 §G.5 的表述。

## 变更记录

- 26-12-23：建立目录；论文草稿入库并提取文本；搭建 Typst 工程与 `just` 取图/编译流程；
  完成 V-G 节草稿（6 小节、1 表、4 图）。

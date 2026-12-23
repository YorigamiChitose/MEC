# 26-12-23 论文 section「人体 MEC 信号测量实验」（Typst）

## 目标

为论文《基于 EIT 电导率先验的磁电耦合血流成像系统》撰写 **V-G 人体 MEC 信号测量**一节。
本轮**只搭框架**：阅读新加入的五篇参考文献，总结它们如何写"人体在体实验"，
并给出本节的小节骨架与图表占位符；正文与图像等用户确定方案后再填。

## 数据与输入

- 论文草稿：`../raw/refs/mec_paper_draft.pdf`（用户提供，只读入库）
- 新加入的五篇参考文献（均在 `../raw/refs/`，只读）：
  - `Magneto-Plethysmographic_Sensor_for_Peripheral_Blood_Flow_Velocity.pdf`
  - `Non-invasive_heart_rate_monitoring_system_using_giant_magneto_resistance_sensor.pdf`
  - `Imaging_forearm_blood_flow_with_pulse-ox_gated_electrical_impedance_tomography.pdf`
  - `Influence_of_Excitation_Frequency_on_the_Performance_of_Peripheral_Blood_Flow_Imaging_using_Electrical_Impedance_Tomography.pdf`
  - `Comparison of three artificial models of the magnetohydrodynamic effect on the electrocardiogram.pdf`
- 文本提取与写法梳理：`../ref/papers/*.txt`（不入库）、[`REFS_INVIVO.md`](REFS_INVIVO.md)
- 图：`../ref/figures/`（由 `just run 26-12-23` 从分析实验复制，不入库）
  - `fig1_space_small.png`、`fig2_space_plates.png` ← `26-12-02_analysis`
  - `raw4_*`、`fold_*`、`noise_budget.png` ← `26-12-20_analysis`
- 实验来源：`26-11-15`（小磁铁）、`26-11-21`（平板）、`26-12-20`（空白对照）

## 方法

**工作流（本轮的约定）**

1. 先读参考文献，总结其"人体在体实验"的写法 → [`REFS_INVIVO.md`](REFS_INVIVO.md)；
2. 只定大框架：`docs/paper/main.typ` 中仅有小节标题 + 待填提示（黄色块）+ 图表占位框（虚线）；
3. **图像暂不绘制**，正文用占位符；等绘制方案确定后再替换为 `image(...)`。

**文件拆分（文字/图 与 格式 分离）**

| 文件 | 作用 | 说明 |
| --- | --- | --- |
| `docs/paper/template.typ` | **只管格式** | 页面、字体、标题样式、图表占位与"待填"块的函数 |
| `docs/paper/main.typ` | **只管装配** | 一级标题 `V. 实验结果`、小节标题 `G. 人体 MEC 信号测量`，以及按顺序 include 各段 |
| `docs/paper/sections/01_intro.typ` | 引子 | 每段一个文件，正文基本是纯文本 |
| `…/02_subject.typ` | `1) 受试者与测量布置:` + 图 11 | 已写简短介绍；设备直接引用§IV-A |
| `…/03_field.typ` | `2) 磁场条件:` + 图 12 | 已写简短介绍 |
| `…/04_acquisition.typ` | `3) 数据采集与处理:` + 表 1 | 仍为"待填"论证链 |
| `…/05_results.typ` | `4) 测量结果:` + 图 13/14 + 表 2 | 仍为"待填"论证链 |

- 交付时只需要 `sections/*.typ` 的**纯文本**与 `../raw/photos/` 的**图片**，格式由他人模板接管；
- 结构：`G` 是 `V. 实验结果` 下的子小节，与 A–F 同级；段内沿用草稿的 `1) 标题: 正文` run-in 写法；
- 图号接着草稿已有的 图 1–10：**图 11 实测场景、图 12 场分布、图 13 波形、图 14 折叠与频谱**（设备不再单列图）；
- 表从 **表 1** 起；
- 未定的正文为黄色"待填"块，未绘制的图为虚线占位框。

**叙述顺序按实际测量历程**：先小磁铁（确认能否测到与心跳同步的信号）→ 后平板（观察改变场分布后的变化）
→ 最后补空白对照（判断周期成分中有多少与磁场无关）。各小节之间都有显式衔接句：

| 衔接位置 | 衔接内容 |
| --- | --- |
| 1) 末尾 | 三种条件在同一受试者、同一电极位置下依次完成 → 引出磁场条件 |
| 2) 开头 | 三种条件并非事先设定，而是随测量进程逐步确定（小磁铁→平板→空白） |
| 2) 末尾 | 三种条件场强相差一个数量级以上，原始信号必须用同一套处理才能比较 → 引出处理 |
| 3) 开头 | 三种条件使用完全相同的采集参数与处理链，且处理链一次确定、不再单独调整 |
| 3) 末尾 | 处理链固定后三种条件得到可比波形与指标 → 引出结果 |
| 4) 开头 | 结果按实际测量顺序给出（小磁铁 → 平板 → 空白），每一步只回答上一步留下的疑问 |

**待填块写的是"论证链"而不是"参数清单"**：每段按
"为什么 → 因此 → 残留什么 → 由此引出下一段"组织，段末留一句过渡到下一小节；
结果段按"证据 → 结论"排序（先波形证明有搏动，再折叠证明可重复，再对比证明随场变化，
最后空白对照证明有多少与场无关），数值只在结论需要时引用、完整数值进表。

## 强制约束（排版）

| 项 | 约束 | 实现 |
| --- | --- | --- |
| 西文字体 | **Times New Roman** | devShell 引入 `pkgs.corefonts`（含 Times New Roman）；该包为 unfree，flake 用 `allowUnfreePredicate` **按包名放行**，不改用户系统级 `nixpkgs.config` |
| 中文字体 | **宋体** | `pkgs.source-han-serif` 的思源宋体（SimSun 不可分发；若目标模板环境已装 SimSun，可在字体表前追加 `"SimSun"`） |
| 中西文间距 | **不加任何空格** | `set text(cjk-latin-spacing: none)`；同时正文按**单行段落**书写，避免硬换行被渲染成空格 |

字体路径由 devShell 注入：`MEC_SERIF_LATIN_DIR`（corefonts）、`MEC_SERIF_CJK_DIR`（思源宋体）；
`justfile` 的 `build` 用 `--font-path` 传入这两个目录。已用 `pdffonts` 确认 PDF 嵌入
`TimesNewRomanPSMT` 与 `SourceHanSerifSC`。

## 参数与环境

- 环境：`nix develop`（`flake.nix` 提供 python/uv/just/typst/corefonts/思源宋体）
- 无随机性

## 复现

```bash
just sync
just run 26-12-23                        # 取图 + 编译 → ref/out/section.pdf
just -f 26-12-23/justfile build          # 只编译（图已在 ref/figures）
just -f 26-12-23/justfile figs           # 只取图
just clean 26-12-23                      # 清 ref/
```

## 结果（本轮）

- 编译产物：`../ref/out/section.pdf`（3 页，仅框架与占位符，无正文、无图像）
- `REFS_INVIVO.md`：五篇文献的受试者/部位/参考信号/同步/指标/呈现方式对照表，
  以及共有写作骨架（9 条）与三条可借鉴做法

> 上一版填满内容的草稿已按用户要求推翻，仅保留本文档的流程记录与参考文献梳理。

## 待办（等用户定）

- 定 1)–4) 每段写什么、写多细（是否报告空白对照、多少细节）；
- 确定图 11–14 的绘制方案后再出图，并替换占位符；
- 表 1/表 2 的字段需与 `26-12-20_analysis/code-draft/output/cases.csv` 对齐；
- 采样率（≈75 Hz）仍为反推值，定稿前需明确表述口径。

## 变更记录

- 26-12-23：建立目录；论文草稿入库并提取文本；搭建 Typst 工程与 `just` 编译流程。
- 26-12-23：按用户要求**推翻**首版全文草稿；改为"先读文献 → 只定框架 → 图用占位符"的工作流；
  新增 `REFS_INVIVO.md`（五篇在体实验写法对照），`main.typ` 改为纯框架。
- 26-12-23：按用户要求删除 5) 与仿体比较、6) 局限与改进——本节只描述所承担的人体实验。
- 26-12-23：按实际测量历程重排叙述（小磁铁→平板→空白），并在小节之间补充显式衔接句。
- 26-12-23：删除"测试设备"一段与其两图，正文直接声明设备与前文§IV-A一致；小节编号与图号随之顺延。

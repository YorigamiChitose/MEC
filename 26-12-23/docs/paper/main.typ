// 论文 V-G 节：框架（只有标题与占位符，正文待用户确定后再填）
// 编译：just run 26-12-23（或 just -f 26-12-23/justfile build）
// 图像一律用占位块，待绘制方案确定后再替换为 image(...)

#set page(paper: "a4", margin: (x: 2.2cm, y: 2.4cm), numbering: "1")
#set text(font: ("New Computer Modern", "WenQuanYi Micro Hei"), size: 10.5pt,
  lang: "zh", region: "cn")
#set par(justify: true, leading: 0.78em, spacing: 0.9em)
#show heading.where(level: 1): it => {
  v(0.9em)
  text(size: 12pt, weight: "bold", it.body)
  v(0.35em)
}
#show heading.where(level: 2): it => {
  v(0.6em)
  text(size: 10.8pt, weight: "bold", it.body)
  v(0.25em)
}
#show figure.caption: set text(size: 9pt)

// ---- 占位符 ----
#let figph(label, note, h: 5.2cm) = figure(
  block(
    width: 100%,
    height: h,
    stroke: (paint: rgb("#9aa0a6"), thickness: 0.8pt, dash: "dashed"),
    radius: 3pt,
    align(center + horizon, text(size: 9pt, fill: rgb("#5f6368"))[
      图占位 · #label #linebreak() #note
    ]),
  ),
  caption: label,
)

#let tabph(label, note, h: 3.6cm) = figure(
  block(
    width: 100%,
    height: h,
    stroke: (paint: rgb("#9aa0a6"), thickness: 0.8pt, dash: "dashed"),
    radius: 3pt,
    align(center + horizon, text(size: 9pt, fill: rgb("#5f6368"))[
      表占位 · #label #linebreak() #note
    ]),
  ),
  caption: label,
)

#let todo(body) = block(
  width: 100%,
  inset: 6pt,
  fill: rgb("#fff8e1"),
  stroke: (paint: rgb("#f0c36d"), thickness: 0.5pt),
  radius: 2pt,
  text(size: 9pt, fill: rgb("#7a5b00"))[待填： #body],
)

= G. 人体 MEC 信号测量实验

#todo[本节的研究问题、与仿体实验的分工、以及"为何需要空白对照"（一段，约 150 字）]

== G.1 受试者与测量条件

#todo[受试者人数/年龄/健康状态；伦理审批（批号）；体位与静息要求；测量时长与环境]

== G.2 传感器与磁场布置

#todo[电极尺寸/间距/固定方式；三种磁场条件（小磁铁 / 平板 / 空白）的几何与场强；
  与前文 §IV 仿体装置的一致性]

#figph([图 G-1 人体测量布置（待定）], [电极位置、三种磁场条件与手臂截面的关系])

== G.3 参考信号与同步

#todo[有无 ECG / PPG / 超声参考；同步方式；若没有参考，如何论证"看到的是血流"]
#figph([图 G-2 参考信号与 MEC 同步示意（待定）], [仅在有参考信号时保留], h: 4.2cm)

== G.4 采集参数

#todo[激励与磁场条件、采样率（是否已标定）、位宽、每段长度、段数、重复次数]

#tabph([表 G-1 采集参数（待定）], [各条件的采样率/位宽/段长/段数])

== G.5 数据处理与质量判据

#todo[预处理链；周期与模板的定义；SNR 的定义与口径（假设搏动即血流）；
  质量判据（r、伪影水平）；空白基线的扣除方式]

== G.6 结果

#todo[按"典型波形 → 频谱/折叠 → 三条件对比 → 空白对照"的顺序组织；
  每张图配一句结论性描述，数值只引用最终确认过的表]

#figph([图 G-3 典型时域波形（待定）], [原始与处理后，含逐搏标记])
#figph([图 G-4 频域与逐搏一致性（待定）], [谱峰位置与折叠模板])
#figph([图 G-5 三种磁场条件下的对比（待定）], [幅度/SNR/伪影三组数据同尺度])
#tabph([表 G-2 指标汇总（待定）], [周期、峰谷差、电极处场强、SNR、伪影、残差、漂移])

== G.7 讨论与局限

#todo[与仿体结果的差别及原因；场无关成分的处理；量化与采样率的不确定性；
  缺参考信号的限制；下一步改进（同位置有场/无场交替、ECG 回归、s≈d 布电极）]

== G.8 本节小结

#todo[3–4 条要点，每条一句话]

// 论文 V-G 节框架（贴合原草稿的结构）
//   · G 是 "V. 实验结果" 下的子小节，与 A–F 同级
//   · 小节内部沿用草稿的 "1) 小标题: 正文" run-in 编号段落写法
//   · 本节只描述人体实验本身（受试者/布置/采集/结果），不含与仿体的比较、讨论与局限
//   · 图号接着草稿已有的图 1–10，本节从 图 11 起；表从 表 1 起
//   · 正文为"待填"块、图像为虚线占位框，待方案确定后再替换
// 编译：just run 26-12-23

#set page(paper: "a4", margin: (x: 2.2cm, y: 2.4cm), numbering: "1")
#set text(font: ("New Computer Modern", "WenQuanYi Micro Hei"), size: 10.5pt,
  lang: "zh", region: "cn")
#set par(justify: true, leading: 0.78em, spacing: 0.9em, first-line-indent: 2em)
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
#set figure(numbering: none)   // 图号沿用草稿的手写编号（图 11、图 12 …）

// ---- 占位符 ----
#let figph(label, h: 5.2cm) = figure(
  block(
    width: 100%,
    height: h,
    stroke: (paint: rgb("#9aa0a6"), thickness: 0.8pt, dash: "dashed"),
    radius: 3pt,
    align(center + horizon, text(size: 9pt, fill: rgb("#5f6368"))[图占位 · #label]),
  ),
  caption: label,
)

#let tabph(label, h: 3.0cm) = figure(
  block(
    width: 100%,
    height: h,
    stroke: (paint: rgb("#9aa0a6"), thickness: 0.8pt, dash: "dashed"),
    radius: 3pt,
    align(center + horizon, text(size: 9pt, fill: rgb("#5f6368"))[表占位 · #label]),
  ),
  caption: label,
)

#let photoph(label, h: 3.4cm) = block(
  width: 100%,
  height: h,
  stroke: (paint: rgb("#9aa0a6"), thickness: 0.8pt, dash: "dashed"),
  radius: 3pt,
  align(center + horizon, text(size: 8.5pt, fill: rgb("#5f6368"))[照片占位 #label]),
)

#let todo(body) = block(
  width: 100%,
  inset: 6pt,
  fill: rgb("#fff8e1"),
  stroke: (paint: rgb("#f0c36d"), thickness: 0.5pt),
  radius: 2pt,
  text(size: 9pt, fill: rgb("#7a5b00"))[待填： #body],
)

= V. 实验结果

// 下面仅为该节中的 G 小节；A–F 由其余部分撰写，此处不展开。

== G. 人体 MEC 信号测量

#todo[
  两句话交代本节的组织逻辑：为什么要在仿体之外做人体测量（真实前臂的血管深度、
  组织与干扰都不可控，仿体结果不能直接外推），以及下面为什么按
  "受试者与布置 → 磁场条件 → 采集与处理 → 结果" 四步展开（先讲清楚"在哪儿测、为什么这么测"，
  再讲"怎么测"，最后才是"测到了什么"）。
]

*1) 受试者与测量布置:* #todo[
  *测哪里、为什么测这里*：前臂掌侧浅表动脉，血流方向与外加磁场大致垂直，
  才能产生可被体表电极拾取的感应电位。
  *电极怎么放*：贴附于上表面、位置固定，便于三次测量之间的可比性；
  布置方式与前文仿体装置保持一致，使人体系与仿体系唯一的差别落在"被测对象"上。
  *场景怎么呈现*：三种条件各配一张实拍照片（同机位、能看清电极与磁体位置），
  见图 11；测试设备另用两小图（图 12）交代，文字只描述与物理相关的那几处
  （电极贴近浅表动脉、磁场方向与血流垂直）。
  *由此引出下一段*：同样的电极，接下来要比较三种不同的磁场条件。
]

#figure(
  grid(columns: 3, gutter: 6pt,
    photoph[(a) 空白对照],
    photoph[(b) 小磁铁],
    photoph[(c) 平板磁铁],
  ),
  caption: [图 11. 三种条件下的实测场景：(a) 无磁场（空白对照）；(b) 小磁铁；(c) 平板磁铁。],
)

#figure(
  grid(columns: 2, gutter: 8pt,
    photoph([(a)], h: 3.2cm),
    photoph([(b)], h: 3.2cm),
  ),
  caption: [图 12. 测试设备。],
)

*2) 磁场条件:* #todo[
  *为什么要三种条件*：单一磁场下"测到了什么"无法归因，因此设置
  小磁铁（局部强场）、平板（均匀弱场）与空白对照（无场）三种条件，
  其余条件完全一致，构成"信号随场强/分布如何变化"的对照逻辑。
  *各条件的物理差别*：场强量级、空间分布（局部 vs 均匀）与电极处的取值。
  *由此引出下一段*：条件之间的差别是幅度与分布，因此采集与处理必须保证
  三组之间只有磁场不同，其余环节完全一致。
]

#figph([图 13. 三种条件下的磁场分布])

*3) 数据采集与处理:* #todo[
  *为什么要处理*：原始信号被周期性的 fs/5 伪影主导，不先去掉这层确定性干扰，
  就看不出慢变的搏动——这一步是全节结果能否成立的前提。
  *因此处理顺序是"先除确定性干扰，再谈周期性"*：去尖峰 → 去 fs/5 → 平滑与低通 →
  定周期 → 相位折叠。每一步只在下一阶段讨论，避免一上来罗列参数。
  *残留什么*：扣除后的残差决定信噪比，所以 SNR 的定义必须紧跟其后交代
  （明确"把周期性搏动整体当作血流信号"这一口径）。
  *参数只在有因果的地方出现*：采样率决定能否分辨心跳频率、位宽决定量化台阶，
  其余参数放到表中。
  *由此引出下一段*：处理完成后，用同一套流程分别作用于三种条件，得到可比较的结果。
]

#tabph([表 1. 采集与处理参数])

*4) 测量结果:* #todo[
  *按"从证据到结论"的顺序展开，而不是先罗列数据*：
  先给一段典型波形，说明"确实能看到与心跳同步的起伏"；
  再给相位折叠，说明"不是偶发的一两拍，而是逐搏可重复"；
  然后给三种条件的对比，说明"这种起伏随磁场变化"；
  最后用空白对照说明"其中有多少与磁场无关"。每一步都回答上一步留下的疑问。
  *数值退居支撑地位*：周期、峰谷差、电极处场强、SNR 等只在上述结论需要时引用，
  完整数值统一放表中。
]

#figph([图 14. 典型时域波形])
#figph([图 15. 相位折叠与频谱])
#tabph([表 2. 三种条件下的指标])

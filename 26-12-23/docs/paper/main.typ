// 论文 V-G 节框架（贴合原草稿的结构）
//   · G 是 "V. 实验结果" 下的子小节，与 A–F 同级
//   · 小节内部沿用草稿的 "1) 小标题: 正文" run-in 编号段落写法
//   · 图号接着草稿已有的图 1–10，本节从 图 11 起；表沿用 表 1 起（草稿尚无表格）
//   · 正文一律为"待填"块，图像一律为虚线占位框，待方案确定后再替换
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

#let tabph(label, note, h: 3.4cm) = figure(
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

= V. 实验结果

// 下面仅为该节中的 G 小节；A–F（仿体平台、外加磁场、驱动幅度、脉动频率、
// 连续稳定性、电导率）由其余部分撰写，此处不展开。

== G. 人体 MEC 信号测量

#todo[三两句交代：为什么在仿体之外还要做人体测量，以及本节要回答的问题
  （能否在真实前臂上获得可重复的 MEC 搏动成分；有多大比例与磁场相关）]

*1) 受试者与测量布置:* #todo[受试者人数/性别/年龄/健康状态；伦理审批（如有则给批号）；
  体位与静息要求；前臂放置方式；电极尺寸、间距与固定方式；与前文 §IV 仿体装置的对应关系]

#figph([图 11. 人体测量布置], [电极位置、三种磁场条件与小臂截面的关系])

*2) 磁场条件:* #todo[三种条件（小磁铁 / 平板 / 空白对照）的几何尺寸、场强与均匀性；
  引用前文磁场测量结果；说明"空白对照"如何实现（撤去磁体、其余不变）]

#figph([图 12. 三种磁场条件下的场强分布], [小磁铁与平板，含电极位置与手臂截面])

*3) 数据采集与处理:* #todo[采样率（是否已标定）、位宽、每段长度与段数；
  预处理链（去尖峰、fs/5 伪影扣除、低通、周期估计、相位折叠）；
  SNR 的定义与口径（明确"假设周期性搏动即血流信号"）]

#tabph([表 1. 采集与处理参数], [各条件的采样率、位宽、段长、段数])

*4) 测量结果:* #todo[按"典型波形 → 相位折叠/频谱 → 三条件对比 → 空白对照"展开；
  表格给出周期、峰谷差、电极处场强、逐搏相关、SNR、伪影与残差]

#figph([图 13. 典型时域波形], [三条件同尺度，含逐搏标记])
#figph([图 14. 相位折叠与频谱], [三条件的逐搏一致性与谱峰])
#tabph([表 2. 三种条件下的指标汇总], [周期、峰谷差、电极处场强、逐搏相关、SNR、伪影、残差、漂移])

*5) 与仿体结果的比较:* #todo[与 §V-A 仿体实验的差别（场强、血管深度、场无关干扰、量化）；
  解释人体 SNR 明显偏低的原因，并区分"场相关成分"与"场无关成分"]

*6) 局限与改进:* #todo[无参考信号（ECG/PPG/流量真值）、采样率与位宽、单受试者与重复性、
  电极未按 s≈d 布置；改进方向：同位置有场/无场交替采集、ECG 回归与正反相减、
  超声测血管深度后再布电极]

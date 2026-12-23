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

#todo[为何做人体测量、本节回答什么]

*1) 受试者与测量布置:* #todo[受试者、体位、电极位置与固定方式]

#figph([图 11. 人体测量布置])

*2) 磁场条件:* #todo[三种条件的场强与几何]

#figph([图 12. 三种条件下的磁场分布])

*3) 数据采集与处理:* #todo[采集参数、处理链、SNR 口径]

#tabph([表 1. 采集与处理参数])

*4) 测量结果:* #todo[波形、相位折叠、指标汇总]

#figph([图 13. 典型时域波形])
#figph([图 14. 相位折叠与频谱])
#tabph([表 2. 三种条件下的指标])

// ============================================================
// 排版模板：只放"格式"，不放任何内容
// 内容在 main.typ 与 sections/*.typ 中，二者可独立替换
// ============================================================

#let paper(body) = {
  set page(paper: "a4", margin: (x: 2.2cm, y: 2.4cm), numbering: "1")
  // 【强制约束】西文 Times New Roman，中文宋体（优先真宋体，其次思源宋体）；
  // 中西文之间不插入任何空白（关闭 Typst 的自动间距）
  set text(
    // 西文：Times New Roman（corefonts）；中文：思源宋体（SimSun 不可分发，
    // 若目标模板所在环境装有 SimSun，可在前面追加 "SimSun"）
    font: ("Times New Roman", "Source Han Serif SC"),
    size: 10.5pt, lang: "zh", region: "cn",
    cjk-latin-spacing: none,
  )
  set par(justify: true, leading: 0.78em, spacing: 0.9em, first-line-indent: 2em)

  show heading.where(level: 1): it => {
    v(0.9em)
    text(size: 12pt, weight: "bold", it.body)
    v(0.35em)
  }
  show heading.where(level: 2): it => {
    v(0.6em)
    text(size: 10.8pt, weight: "bold", it.body)
    v(0.25em)
  }
  show figure.caption: set text(size: 9pt)
  set figure(numbering: none)   // 图号沿用草稿的手写编号（图 11、图 12 …）

  body
}

// ---- 占位符（内容未定时使用；定稿时替换为 image(...)）----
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

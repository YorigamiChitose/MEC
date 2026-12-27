// 预览包装：单独编译 section3_acquisition.typ 用（并入论文工程后不需要）。
// 按"双列排版"预览：图 13/图 14 均按单栏宽设计，width: 100% 即一栏。
//   typst compile --root . --font-path "$MEC_SERIF_LATIN_DIR" --font-path "$MEC_SERIF_CJK_DIR" \
//     26-12-24_sigproc_analysis/docs/preview.typ /tmp/section3.pdf
#set page(paper: "a4", margin: (x: 1.6cm, y: 2.0cm), columns: 2)
#set text(font: ("Times New Roman", "Source Han Serif SC"), size: 9.5pt,
  lang: "zh", region: "cn", cjk-latin-spacing: none)
#set par(justify: true, leading: 0.72em, spacing: 0.8em, first-line-indent: 2em)
#set figure(numbering: none)
#show figure.caption: set text(size: 8pt)
#include "section3_acquisition.typ"

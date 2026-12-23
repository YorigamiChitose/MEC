// 论文 V-G 节：装配入口（只做装配，不含正文）
//   格式 → template.typ
//   正文 → sections/*.typ（每段一个文件，基本是纯文本）
// 编译：just run 26-12-23

#import "template.typ": paper

#show: paper

= V. 实验结果

// 下面仅为该节中的 G 小节；A–F 由其余部分撰写，此处不展开。

== G. 人体 MEC 信号测量

#include "sections/01_intro.typ"
#include "sections/02_equipment.typ"
#include "sections/03_subject.typ"
#include "sections/04_field.typ"
#include "sections/05_acquisition.typ"
#include "sections/06_results.typ"

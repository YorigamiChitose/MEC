// 论文V-G节：装配入口（只做装配，不含正文）
//   格式 → template.typ
//   正文 → sections/*.typ（每段一个文件，基本是纯文本）
// 编译：just run 26-12-23

#import "template.typ": paper

#show: paper

= V. 实验结果

// 下面仅为该节中的G小节；A–F由其余部分撰写，此处不展开。

== G. 人体MEC信号测量

#include "sections/01_intro.typ"      // 整体说明
#include "sections/02_subject.typ"     // 受试者与测量布置
#include "sections/03_field.typ"       // 磁场条件
#include "sections/04_acquisition.typ" // 数据采集与处理
#include "sections/05_results.typ"     // 测量结果

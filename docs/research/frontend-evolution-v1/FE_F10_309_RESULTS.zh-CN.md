# FE-F10-309 历史分流门控 ARM 增量

[预注册](FE_F10_309_PLAN.zh-CN.md) · [数据](FE_F10_309.results.json) · [程序](../../../tests/research/f10_reference/partition_gate_object.cmake)

按 300 的 GCC 6.3.1 Cortex-A7 hard-float O3 独立对象口径复编。两次对应对象和栈报告分别逐字节一致。生成器只移除自检与主驱动，门控函数另导出。替换数据内 objects 的临时路径即可从 297、308 生成源复测。

|字节|297|308|
|---|---:|---:|
|text|3308|3808|
|每流 correction_t|9512|9800|
|correct_output 自身栈|120|128|
|restore_period 自身栈|424|424|
|prepare_reference 自身栈|40|40|

gate_start 与 gate_end 自身静态栈分别为 72 和 20 字节。双流额外 576 字节持久状态。拒绝错误 297 身份，四组主机 66、66、61、61 通过。不能从静态对象推断整线程峰值、实时性和设备功耗。

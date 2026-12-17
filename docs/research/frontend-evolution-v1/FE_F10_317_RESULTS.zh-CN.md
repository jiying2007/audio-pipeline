# FE-F10-317 删除麦克风统计的 ARM 增量

[预注册](FE_F10_317_PLAN.zh-CN.md) · [数据](FE_F10_317.results.json) · [程序](../../../tests/research/f10_reference/render_gate_object.cmake)

沿用 309 的 GCC 6.3.1 Cortex-A7 hard-float O3 独立对象口径，按 objects 命令替换临时目录，从两版隔离源复编。两次对应对象与栈报告分别相同。错误源身份拒绝。主机 66、66、61、61 通过。

|字节|308|314|
|---|---:|---:|
|text|3808|2896|
|每流 correction_t|9800|9248|
|gate_start 自身静态栈|72|0|
|correct_output 自身静态栈|128|120|
|restore_period 自身静态栈|424|424|

两实例合计少 1104 字节持久状态，314 不再需要 gate_end。gate_start 栈为编译器 .su 数值，不能推断整个调用链或设备峰值。未实测耗时、功耗或热表现。

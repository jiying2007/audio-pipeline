# FE-F10-289 衰减保护 ARM 栈复核

[预注册](FE_F10_289_PLAN.zh-CN.md) · [数据](FE_F10_289.results.json) · [程序](../../../tests/research/f10_reference/falling_direction/CMakeLists.txt)

按第 282 批口径，在各自构建目录用 objects 的 cfg 及 ops 重现。固定 Linaro GCC 6.3.1、Cortex-A7 hard float、O3，四配置各两次对象与栈清单逐字节一致。

|后端|text 字节 269 → 286|单实例字节|stream_step 自身静态栈字节|
|---|---:|---:|---:|
|MDF|9546 → 9702|78080|2152 → 2160|
|NLMS|9542 → 9698|68128|2152 → 2160|

单实例按 nm 的 s 符号计，两后端均低于 80000 字节。各增加 156 字节 text，函数自身栈均增加 8 字节，栈不增假设未满足。主机 66、66、61、61 通过。未测完整调用链栈峰值、设备周期或热功耗。

# FE-F10-262 相邻能量 ARM 复编

[预注册](FE_F10_262_PLAN.zh-CN.md) · [数据](FE_F10_262.results.json) · [程序](../../../tests/research/f10_reference/energy_adjacent/CMakeLists.txt)

用第 209 批口径重编 208 与 260 的 direction.c。按数据 objects 的 cfg 配置后在各自构建目录复现 ops。Linaro GCC 6.3.1，Cortex-A7 hard-float，NEON VFPv4，O3，关闭浮点收缩。四种配置各编两次，对象和 .su 分别逐字节相同。

|后端|对象 text 字节 208 → 260|单实例字节|stream_step 自身静态栈字节|
|---|---:|---:|---:|
|MDF|9226 → 9122|78080|2136|
|NLMS|9218 → 9122|68128|2136|

单实例取 nm 的 s 符号，探针 bss 含两个实例。两项内存量均未增加，单实例低于 80000 字节。每个执行原相关计算的 160 点帧可省去 158 项二样点乘积累加。四组主机测试通过 66、66、61、61 项。未测完整调用链峰值、目标周期、功耗和持续运行表现。

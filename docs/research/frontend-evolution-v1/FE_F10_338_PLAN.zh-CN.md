# FE-F10-338 首次修正显式 FMA 的 ARM 代价

冻结 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b、317 资源记录 ab607b78b56ae01456525f91e2150b6cadcfbb4810e4062b2ec87ae124f4928b 和 337 源 cbb1f0fe495a0e5bdad5adb8765cd8d7e93244cffa592f387cfce652ebfb814b。只比较 314、337 独立对象，复用 317 的 GCC 6.3.1、Cortex-A7 hard-float、O3、-ffp-contract=off、相同抽取边界。假设显式 fmaf 生成标量硬件指令，不新增外部函数调用，持久状态与 correct_output 自身静态栈不增。另报 text 变化，不据此判断耗时或产品可用性。检查工具摘要、错误源拒绝、每版两次编译对象与栈报告一致、314 对应 317 原始指标，反汇编和未定义符号，两次各 40 秒，主机四组。

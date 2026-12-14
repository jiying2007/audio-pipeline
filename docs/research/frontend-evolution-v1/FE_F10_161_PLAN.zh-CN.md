# FE-F10-161 参考匹配的 Cortex-A7 对象比较

基线 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b。只比较第 158 和 160 批生成的 direction.c，源 SHA-256 分别为 14ad139dfd1a42118ed3e7b9981836573662bd7f210318ab7b25fbedf038ca28、43d3736f9140051ae3fc0b072c7d25ab11684b1a1312bba422a35dd88e43eb08。复用第 113 批 Linaro GCC 6.3.1 Cortex-A7 NEON hard float、Release、-ffp-contract=off、-fstack-usage。MDF 和 NLMS 每版本各构建一次，重新编译同一源对象复核。记录实际编译参数、对象哈希、text/data/bss、符号表和静态栈。假设不增加每流状态，保留 80000 字节上限。报告栈及代码变动，不虚构运行时间、整体线程峰值或目标板结果。测量与第 160 批声学等价检查独立，每构建限 180 秒。

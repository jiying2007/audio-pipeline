# LT13 Cortex-A32 对象级资源预检：原始失败与只读恢复

#1002 / #657。冻结原方法 e850fbb029bbe5438b2ca13b84d1e0c1a501dd7d；原 LT12 完整证据包与三份 C 源精确哈希相符。Clang17 执行一次固定 ARMv8-A AArch32 Cortex-A32 hard-float freestanding -O2 编译，原编译命令 exit0，耗时0.138539556s（宿主编译耗时而非目标端运行耗时）。readelf 与 objdump 均成功；原报告因 DWARF 文本格式 (data1) 88 不兼容 FAILED_CLOSED，保留原 failure.json，不伪造原方法成功。

独立只读恢复方法 235999d7b5aa8ac3ca14e579684df0365415d377，精确固定原 object、源码、日志、失败回执哈希；不再次编译、链接、执行或调用报告工具。独立 raw ELF32 LE section/symbol/REL 表解析与原 readelf/objdump 对照成功，全部25个非空 section 表项、三个函数及两个直接调用重定位匹配；DWARF 布局仅从原 readelf 文本恢复，未独立解码 DWARF。

- 原 ARM ELF relocatable 13736B，.text 2720B，.ARM.exidx 24B，三个函数符号 1136/708/864B，未定义具名符号0。
- 编译器静态栈 .su：LT11 56B、LT7 56B、LT12 216B；固定对象中两个直接调用关系核对，已知调用链静态栈记录之和272B，不包括外层调用者、中断栈、最终链接/系统 ABI/runtime 影响，不是实际运行栈峰值保证。
- DWARF 记录 LT12 持久状态104B、请求136B、输出64B，双160点 S16 残差帧640B，四部分合计944B；不是完整 pipeline RAM/RSS。无目标板、QEMU 或真实 SSC305 SDK/sysroot；本对象不验证实际 ABI 兼容、链接、CPU、deadline、功耗或端侧质量。

原对象 SHA256 771678ef4075cbd5f11c029b77b1da40d2c003cc7270854ade881341a9780567；原失败6fcd35c9c8d9e5408260d19338a163fc88676ebba7cdbae0b5a6e1031f2310bb；只读恢复83ab02bb02a33427e52fdd70d22e2f9d1de1660711bf89ce76c7ec8130a13ab1。完整包37981B、18普通成员 SHA256 185b8c3bad10777ec59b83579739822bf514a5e3efa7cd7bdb377755170413b5，Library 持久副本重新取回，17个payload逐一校验通过。原异常 stderr 未单独归档，原 failure.json 记录精确异常和三个原命令/日志。原报告 FAILED_CLOSED 不变，恢复仅为原对象只读报告。

结论 OBJECT_RESOURCE_PREFLIGHT_ONLY_NO_TARGET_EXECUTION_NO_PROMOTION。无新声学或产品 DSP，源算法及生产 SDK 不变。先取得可信物理路径权威及实际目标执行证据，再评估任何恢复晋级。

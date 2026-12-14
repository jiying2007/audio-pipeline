# FE-F10-457 单流 C 特征与控制接入

[预注册](FE_F10_457_PLAN.zh-CN.md) · [数据](FE_F10_457.results.json) · [程序](../../../tools/codex_assets/f10_online_compare.py)

[生成器](../../../tests/research/f10_reference/online/configure.cmake) 以 451 的冻结源为基础，接入[在线判据](../../../tests/research/f10_reference/online/decision.h)和[逐帧入口](../../../tests/research/f10_reference/online/driver.c)。每路复用一次打包 FFT，不从 Python 接收特征或释放请求。10 跳自谱与互谱使用单精度存储，累加与固定投影使用双精度。利用线性中心化的等价关系仅保存过去 100 跳的两路投影。首帧只积累频谱，当前及五跳前的中心化差在后续帧计算。

两轮主机普通、ASan/UBSan、Cortex-A7 仿真完全一致。160 个开发视图 52800 跳相对原分段路径请求、动作、掩码零差异，全部输出样点相等。语音误请求误动作均零，及时请求 12、及时动作 7、声学 44、联合 0。此处用 452 全集训练模型回放开发数据，不作独立结论。双流、复位、180 跳前缀、非法活动位、截断、NaN、错误摘要、缺失程序、仓外预演及双后端 66/66/61/61 通过。

每路状态 61216 B，其中判据 9432 B。Linaro GCC 6.3.1 探针 text 11180 B、BSS 61216 B、follow_step 静态栈 616 B、main 静态栈 2624 B，非调用链最大栈。仅为双麦研究流，外部提供初始校准与活动位，未加入 AEC 或发布配置。

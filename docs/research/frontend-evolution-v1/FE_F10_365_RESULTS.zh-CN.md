# FE-F10-365 双麦流式计时器与 ARM 静态资源

[预注册](FE_F10_365_PLAN.zh-CN.md) · [数据](FE_F10_365.results.json) · [程序](../../../tools/codex_assets/f10_timer_stream.py)

[接口](../../../tests/research/f10_reference/release_timer.h) · [实现](../../../tests/research/f10_reference/release_timer.c) · [探针](../../../tests/research/f10_reference/release_timer_probe.c) · [研究基线](FE_F10_364_RESULTS.zh-CN.md)

独立研究模块，调用方每流持有一个零初始化状态，中断时显式复位。每次输入一个 10 ms 输出跳的原始保护掩码及两套请求。仅 359 有效且 319 未请求时重触发。零掩码仍消耗时限，禁止动作。非法输入返回 −1 且状态不变。

按 356 掩码、319 请求及 361 有效增补重建 640 份，合计 211,200 跳、820 次增补触发、1,642 次延续新增动作、6,144 次总释放。输出逐跳等于 364，剩余计时等于独立滑窗。对不影响触发的输入位另行置一验证不变性。两轮普通和消毒相同，全部 240 种合法状态输入组合、复位、非法输入、流隔离、错误程序及摘要、四组主机通过。

GCC 6.3.1，Cortex-A7 hard-float，O3。两次对象与栈报告逐字节相同，text 124 字节，data 和 bss 均零，调用方每流 1 字节，step 静态栈 4 字节、reset 0，无未定义符号。未包含特征与合成、未测真机耗时，不改变原声学结论。

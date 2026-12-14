# FE-F10-228 NLMS 修正分支 ARM 核算

[预注册](FE_F10_228_PLAN.zh-CN.md) · [数据](FE_F10_228.results.json) · [程序](../../../tests/research/f10_reference/correction_object.cmake)

|Cortex-A7 字节|187 输出修正|223 逐帧投影|227 权重快照|
|---|---:|---:|---:|
|独立对象 text|2368|2528|2584|
|每流 correction_t|3076|3076|6148|
|correct_output 自身静态栈|112|776|776|
|restore_period 自身静态栈|416|416|424|
|prepare_reference 自身静态栈|16|16|16|
|advance_correction 自身静态栈|16|16|16|

按 nm 的 measured_correction 公共符号大小核算，不用未链接对象的 bss 代替。未计通用 AEC 状态及 span。各版有效修正从 live=768 开始，未被下一次修正打断时各样点的点积长度从 767 递减至 1，共 294528 项乘积。快照不减少点积次数。投影增加逐帧统计与暂存，快照另需复制权重。结合第 227 批弱声失败，不保留该版作为部署候选。

用第 187、223、227 批生成对应 cycle.c，按数据 objects 键顺序替换路径执行。Linaro 6.3.1，Cortex-A7，硬浮点，禁止乘加收缩。三版对象和栈报告双编字节一致，错版源拒绝。主机四组 66、66、61、61 项通过。未链接、未测目标运行时间及整线程栈。

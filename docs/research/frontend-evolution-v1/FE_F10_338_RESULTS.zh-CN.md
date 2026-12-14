# FE-F10-338 融合乘减的 ARM 对象复核

[预注册](FE_F10_338_PLAN.zh-CN.md) · [数据](FE_F10_338.results.json) · [程序](../../../tests/research/f10_reference/render_fma_object.cmake)

沿用 [317](FE_F10_317_RESULTS.zh-CN.md) 的 GCC 6.3.1、Cortex-A7 hard-float、O3 和关闭隐式乘加融合的选项。再次核对编译器摘要和 314 基线。337 的 correct_output 增加一条显式 vfms.f32 指令，未新增外部符号。两版分别独立编译两次，对象和栈报告各自相同。

|字节|314|337|
|---|---:|---:|
|text|2896|2928|
|每流 correction_t|9248|9248|
|correct_output 自身静态栈|120|120|
|restore_period 自身静态栈|424|424|

错误源拒绝，四组主机通过。数据中的 objdump 保存相关行。仅为隔离对象，未实测设备时间、功耗、峰值栈或热表现。337 的声学否决不变。

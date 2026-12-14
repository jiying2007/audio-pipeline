# FE-F10-300 残差门控 ARM 核算

[预注册](FE_F10_300_PLAN.zh-CN.md) · [数据](FE_F10_300.results.json) · [程序](../../../tests/research/f10_reference/residual_gate_object.cmake)

Cortex-A7 hard-float GCC 6.3.1，沿用 241 的独立对象编译，禁用浮点融合。按 objects 命令从 291、297 隔离源生成对象，替换为本机空目录。两次编译对象和栈报告分别字节相同。

|字节|291|297|
|---|---:|---:|
|text|2724|3308|
|每流 correction_t|9232|9512|
|correct_output 自身栈|112|120|
|restore_period 自身栈|424|424|
|prepare_reference 自身栈|40|40|

新增 mark_loss、observe 两个符号自身栈分别为 12、8 字节。双实例额外 560 字节状态，修正前逐样点双精度能量累计成本尚未在设备实测。对象排除驱动及自检，含导出函数，未计算调用方代码、整线程高水位或链接后体积。错误源身份拒绝，主机 66、66、61、61 通过。

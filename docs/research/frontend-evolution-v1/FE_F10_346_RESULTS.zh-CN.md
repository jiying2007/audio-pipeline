# FE-F10-346 固定修正窗 ARM 资源复核

[预注册](FE_F10_346_PLAN.zh-CN.md) · [数据](FE_F10_346.results.json) · [程序](../../../tests/research/f10_reference/single_window_object.cmake)

与 [338](FE_F10_338_RESULTS.zh-CN.md) 同口径，GCC 6.3.1，Cortex-A7 hard-float，O3，禁止隐式浮点融合。固定修正窗保留 vfms.f32，未新增外部未定义符号。

|字节|337 全窗|342 固定窗|
|---|---:|---:|
|text|2928|2952|
|correct_output 代码|728|752|
|correct_output 静态栈|120|120|
|每流状态|9248|9248|

首次提取在临时目录解析嵌套 CMake 依赖失败，该次负测不能证明身份校验。改为直接引用同一提取器后，错误源被摘要检查拒绝。重新编译两版，各两次对象及栈报告一致。四组主机通过。仅为独立对象，未测设备耗时、功耗、热或峰值栈。

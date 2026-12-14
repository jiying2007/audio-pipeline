# FE-F10-286 快速衰减增权完整复核

[预注册](FE_F10_286_PLAN.zh-CN.md) · [数据](FE_F10_286.results.json) · [程序](../../../tools/codex_assets/f10_falling_trace.py)

[隔离探针](../../../tests/research/f10_reference/falling_direction/CMakeLists.txt)以历史能量替代相邻资格标记，只有残差 RMS 至少减半时才允许 279 原有增权。[回归生成程序](../../../tests/research/f10_reference/falling_direction/regression.cmake)用输入和 160 轨迹独立重建。第 284 批两组 2900 Hz 在正负极性的晚窗配对增量变为 −0.001058、−0.000161、−0.000863、−0.000068。

276 条历史开发输入中，核心 116/128，不失去 261 原通过，保留 12 条旧失败。两条 MDF 恢复、24 对局部、28 组扩展、12 组压力和 4 组包络均满足原规则。按 builds、generate、command、san 置换临时路径。两轮普通和全量消毒一致，仓外帮助、预检、旧程序拒绝、逐帧核对、未来截断和主机 66、66、61、61 项通过。

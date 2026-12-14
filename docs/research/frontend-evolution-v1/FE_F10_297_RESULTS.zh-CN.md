# FE-F10-297 逐通道残差门控恢复复测

[预注册](FE_F10_297_PLAN.zh-CN.md) · [数据](FE_F10_297.results.json) · [程序](../../../tools/codex_assets/f10_history_snapshot.py)

[门控实现](../../../tests/research/f10_reference/snapshot_residual_gate.cmake) · [恢复评价](../../../tests/research/f10_reference/snapshot_residual_eval.cmake)

两轮 80 视图相同。相对 136 单次改善 14、退化 4，重复改善 15、退化 4，各 10/10 组通过。相对 293，单次净改善由 12 降至 10，重复由 8 升至 11。最差退化仍为 0.394058、0.382272 dB。单次可辨识的回退与修正分别 10、18 条，重复分别 25、19 条，其余两分支评分一致。没有用案例编号或未来长度决策。

仅为已知缺失标记下的隔离 NLMS 实验。初次编译时修正前能量累积需要可写状态，修复限定符后常规、消毒自检通过。首例通道 0 的消毒、隐藏参考与未来扰动通过，错误 291 身份拒绝，主机 66、66、61、61 通过。恢复结果不覆盖弱声或 ARM。

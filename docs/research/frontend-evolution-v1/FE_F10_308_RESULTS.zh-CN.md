# FE-F10-308 按缺口历史门控的恢复实测

[预注册](FE_F10_308_PLAN.zh-CN.md) · [数据](FE_F10_308.results.json) · [程序](../../../tools/codex_assets/f10_history_snapshot.py)

[C 探针生成器](../../../tests/research/f10_reference/snapshot_partition_gate.cmake) · [评价生成器](../../../tests/research/f10_reference/snapshot_partition_eval.cmake)

两轮逐项相同。相对 136，单次改善 4、持平 76、退化 0，重复改善 2、持平 78、退化 0，各 10/10 补零组通过，短缺口净改善与 307 吻合。单次可辨识修正 4、回退 24，重复修正 2、回退 42，其余两支同分。覆盖较小，尚未测试独立输入。

第一次两轮均在汇总短缺口时因 NumPy 布尔值相减报错，未计分。已记录失败命令和旧生成器摘要，改用整数计数后从头双跑。算法二进制不变。自检、首例通道 0 消毒和未来扰动、错误身份拒绝通过，主机 66、66、61、61 通过。

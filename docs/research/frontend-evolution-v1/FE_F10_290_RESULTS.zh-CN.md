# FE-F10-290 按后续观测选择快照

[预注册](FE_F10_290_PLAN.zh-CN.md) · [数据](FE_F10_290.results.json) · [程序](../../../tools/codex_assets/f10_snapshot_boundary.py)

[选择逻辑](../../../tests/research/f10_reference/snapshot_validation.cmake) · [评价生成器](../../../tests/research/f10_reference/snapshot_validation_290.cmake)

两次逐项一致。单次缺口 44/44、重复缺口 5/44 起点的配对误差上升，最大增量分别为 0.001687553、0.000262770。两组均在 160–175 超出一个 ULP，176–203 未超界。纯回声各改变 767 个输出样点。与 238 相同的失败分界仍在，不能据此推断所有输入都选中了同一组权重。否决，未使用独立数据。

常规与消毒自检通过，消毒对照只覆盖预注册子集。错误的 237 二进制被拒绝，四组 CTest 66、66、61、61 全通过。额外内积没有换来边界收益，不进入默认路径。

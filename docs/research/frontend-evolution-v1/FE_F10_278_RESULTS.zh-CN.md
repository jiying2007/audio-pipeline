# FE-F10-278 分段方向权重载波反例

[预注册](FE_F10_278_PLAN.zh-CN.md) · [数据](FE_F10_278.results.json) · [程序](../../../tools/codex_assets/f10_energy_adjacent.py)

[复测程序](../../../tests/research/f10_reference/direction_weight/replay.cmake)复用第 269 批评价。40 条原判据通过，208 激活没有丢失，4 路纯回声不变。相对 208 晚窗配对退化 10 条，相对 260 退化 16 条，最大增加 0.022388。其中 MDF 14 条，NLMS 2 条。起声窗与晚窗混合误差均未增加。保留失败，不将第 277 批用于独立评价。

按 builds、command、san 替换临时路径。误传 269 被拒绝，仓外帮助和预检、未来截断、两轮普通与消毒结果一致、主机 66、66、61、61 项通过。

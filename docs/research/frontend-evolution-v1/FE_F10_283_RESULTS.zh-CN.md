# FE-F10-283 增权策略双路径与参考复测

[预注册](FE_F10_283_PLAN.zh-CN.md) · [数据](FE_F10_283.results.json) · [程序](../../../tools/codex_assets/f10_fraction_stress.py)

[生成程序](../../../tests/research/f10_reference/bounded_direction/stress.cmake)只变更候选身份与批号。两组参考种子和第二条延迟 47 样点的回声路径，各覆盖 MDF、NLMS，call、assistant 及两极性。相对 160 的弱声由 18/24 增至 24/24，无失去。含第二条回声路径的 8 条均通过，12 路纯回声均满足原要求。两窗混合和配对误差均无增加。

对照 261 的 stress，逐组核对后端、配置、种子、第二路径、极性及 baseline。22 条至少一项误差下降，零上升。relative_to_261 的 power 按起声、晚窗排序，rows 按混合起声、混合晚窗、配对起声、配对晚窗排序。仅为合成开发压力子集，不能代替完整历史复测、真实多径语音或设备测试。

按 builds、command 和 san 替换路径。两轮普通与消毒版一致。仓外帮助和预检、误传 269 拒绝、上游核验、四组主机 66、66、61、61 项通过。

# FE-F10-287 衰减保护稀疏与载波复核

[预注册](FE_F10_287_PLAN.zh-CN.md) · [数据](FE_F10_287.results.json) · [程序](../../../tools/codex_assets/f10_quantized_exit.py)

[生成入口](../../../tests/research/f10_reference/falling_direction/replay.cmake)只适配候选身份。稀疏两套 48 条全部满足原弱声条件，索引 30、42 的发声帧收益保留且停声损伤为零。连续载波 40 条均通过，未丢 208 激活，较 208 恢复 8 条。相对 260 两窗混合与配对差值均为零，因此没有保留 279 对部分载波的额外改善。两套纯回声均通过。

按 builds、command、carrier_command 替换路径，两套分别带和不带 --san。各普通两轮与消毒一致。仓外帮助及预检、误传 269 拒绝、未来截断、主机 66、66、61、61 项通过。

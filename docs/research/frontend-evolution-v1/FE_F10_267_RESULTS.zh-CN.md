# FE-F10-267 连续载波复测中止

[预注册](FE_F10_267_PLAN.zh-CN.md) · [数据](FE_F10_267.results.json) · [程序](../../../tools/codex_assets/f10_energy_adjacent.py)

[生成入口](../../../tests/research/f10_reference/quantized_exit/carriers.cmake)仅替换 260 程序的候选身份与批号。首次生成因使用绝对路径未匹配相对路径而被拒绝，改为锁定原程序的相对路径串。仓外帮助和预检通过，260 误传被拒绝。

普通两轮和消毒一轮均在 trial 的 baseline or activity drift 检查退出，未得到全量声学得分，保留失败。该检查合并了基线分数不符和旧激活帧丢失，须另批区分。四个 isolation 进程均返回 0，主机 66、66、61、61 项通过。

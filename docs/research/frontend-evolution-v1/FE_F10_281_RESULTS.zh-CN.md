# FE-F10-281 弱尾音与六延迟复测

[预注册](FE_F10_281_PLAN.zh-CN.md) · [数据](FE_F10_281.results.json) · [程序](../../../tools/codex_assets/f10_quantized_exit.py)

[生成程序](../../../tests/research/f10_reference/bounded_direction/sparse.cmake)复用 266 与 [270](../../../tools/codex_assets/f10_interval_delay.py) 评分，只更换 279 探针身份。稀疏两套从 47/48 到 48/48，索引 25 稳定正极性恢复。相对 269 有 14 条至少一个误差下降，零上升，索引 30、42 的停声反例仍满足要求。六延迟组相对 270 各项误差差值均为零，80 样点 MDF 正极性仍失败。与稀疏组共享 4 个 1 样点视图。两组均无相对 160 的混合或配对退化，4 路与 12 路纯回声分别一致。delta 每行按起声混合、起声配对、晚窗混合、晚窗配对排列。

按 builds、command、delay_command 替换路径，两套命令分别带及不带 --san。各普通两次与消毒一次逐项一致。仓外帮助、预检、拒绝 269 和主机四组 66、66、61、61 项均通过。

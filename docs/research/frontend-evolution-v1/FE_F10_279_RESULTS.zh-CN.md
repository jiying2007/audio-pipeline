# FE-F10-279 单位增益约束保留稳定尾音

[预注册](FE_F10_279_PLAN.zh-CN.md) · [数据](FE_F10_279.results.json) · [程序](../../../tools/codex_assets/f10_weak_cross.py)

[隔离探针](../../../tests/research/f10_reference/bounded_direction/CMakeLists.txt)只对增权增加 gain × 32768 ≤ 1 的约束。[生成入口](../../../tests/research/f10_reference/bounded_direction/evaluate.cmake)继续复用第 275 批测量方法。两后端 12 条开发视图与 277 数据逐项一致，稳定正极性投影差 +0.039797，80 样点 MDF 正极性未恢复。6 路纯回声未变。不能由本组推断增益限制消除了连续载波损伤。

按 builds、generate、command、san 替换路径。普通两次及消毒一次一致，误传 269 被拒绝，仓外帮助和预检、上游、未来截断与四组主机 66、66、61、61 项通过。

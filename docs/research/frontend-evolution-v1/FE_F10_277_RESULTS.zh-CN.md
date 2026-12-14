# FE-F10-277 分段权重恢复稳定尾音

[预注册](FE_F10_277_PLAN.zh-CN.md) · [数据](FE_F10_277.results.json) · [程序](../../../tools/codex_assets/f10_weak_cross.py)

[隔离探针](../../../tests/research/f10_reference/direction_weight/CMakeLists.txt)仅在原新增分支按正归一化内积是否达到 1/2 选择 3/8 或 3/32，复用原内积与能量。没有增加等待帧或场景输入。[生成入口](../../../tests/research/f10_reference/direction_weight/evaluate.cmake)沿用 275 协议。

12 个开发视图 10 → 11。索引 1 稳定 MDF 正极性晚窗投影差从 −0.019309 到 +0.039797，超过 0.03。相对 269 晚窗混合误差减少 0.158146，配对减少 0.159314，其余 11 个视图的两窗误差差值均为零。80 样点正极性 MDF 仍无投影增益，不能和已否决的 273 结果合并计数。相对 160 两窗无新增退化，6 路纯回声不变。

按 builds、generate、command 和 san 替换路径。仓外帮助及预检、拒绝 269、未来截断与上游校验通过。普通两轮和消毒版一致，主机 66、66、61、61 项通过。仅为单帧实验结论。

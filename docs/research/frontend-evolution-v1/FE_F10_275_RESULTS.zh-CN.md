# FE-F10-275 稳定路径混合加倍反例

[预注册](FE_F10_275_PLAN.zh-CN.md) · [数据](FE_F10_275.results.json) · [程序](../../../tools/codex_assets/f10_weak_cross.py)

[隔离 C 探针](../../../tests/research/f10_reference/double_fraction/CMakeLists.txt)和[生成入口](../../../tests/research/f10_reference/double_fraction/evaluate.cmake)。稳定 MDF 正极性投影增量 −0.019309 → +0.000393，仍低于 0.03。12 条中保留原 10 条通过，无新增通过。相对 160，索引 2、3、4 晚窗配对退化 +0.803657、+0.659762、+0.557573，分别对应 MDF 的 1 样点负、正极性及 80 样点负极性。相对 269 另有索引 9 出现误差增加。拒绝整体加倍，不进入载波及公开评价。

按 builds、generate、command 和 san 替换路径。普通两轮和消毒一致。首个负例同时改错脚本目录，修正为只传入 269 程序后由身份检查拒绝。仓外帮助和预检、稳定正极性截断、纯回声一致、主机 66、66、61、61 通过。

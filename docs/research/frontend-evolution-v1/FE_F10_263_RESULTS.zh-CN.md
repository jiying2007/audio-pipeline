# FE-F10-263 相邻能量公开语音复测

[预注册](FE_F10_263_PLAN.zh-CN.md) · [数据](FE_F10_263.results.json) · [程序](../../../tools/codex_assets/f10_adjacent_public.py)

冻结假设和联合验收均未满足。对照第 160 批，原判据增加 82 条、失去 0 条，8 组纯回声通过。相对[第 212 批](FE_F10_212_RESULTS.zh-CN.md)，联合判据新增 102 条、失去 2 条，200 增至 300。13 条旧配对退化恢复 11 条。按零基索引，49、51 在突变晚窗持续退化，192、194 在稳定起声窗新增退化并失去联合通过。四条均为弱声，混合误差下降而配对误差增加，最大增量 2.471110。不能只用混合误差判定保护成功。保留反例，禁止用该组样本继续选参。

|路径|两窗可计|原判据|联合判据|配对退化|
|---|---:|---:|---:|---:|
|稳定|168/176|141|139|2|
|突变|168/176|163|161|2|

按[第 204 批](FE_F10_204_RESULTS.zh-CN.md)来源使用历史 Microsoft math1/2、AMI Consortium / University of Edinburgh（Carletta 等，MLMI 2005，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)），截取、选路或下混、缩放和合成混音。22 段为历史复测，16 个无起声能量视图保留 null。尚缺新独立评价。

按 160、260 构建，用[生成脚本](../../../tests/research/f10_reference/energy_adjacent/public.cmake)执行数据 builds，替换路径后执行 command 一次。保留 212 的比较顺序、差值与联合规则。仓外 help、dry-run 通过，误传 208 二进制被拒绝。主机四组通过 66、66、61、61 项。

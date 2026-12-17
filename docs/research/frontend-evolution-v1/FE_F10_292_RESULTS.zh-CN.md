# FE-F10-292 修正量按 PCM 步长取整

[预注册](FE_F10_292_PLAN.zh-CN.md) · [数据](FE_F10_292.results.json) · [程序](../../../tools/codex_assets/f10_snapshot_boundary.py)

[修正生成器](../../../tests/research/f10_reference/snapshot_pcm.cmake) · [评价生成器](../../../tests/research/f10_reference/snapshot_validation_292.cmake)

两次一致。单次和重复缺口的最大配对波形差均降至 9.31323e-10 以下，超一个 ULP 仍为零。但纯回声改动样点由各 767 降至 709、748，严格退化从 27、4 增至 44、13。误差最大增加 3.05109e-10、1.74689e-10。数量门槛不满足，否决。

原始和四个边界消毒对照一致，常规与消毒自检、前缀与晚窗通过，拒绝 237 二进制。四组主机 66、66、61、61 通过。未动生产代码或独立输入。

# FE-F10-291 延长双槽轮转间隔

[预注册](FE_F10_291_PLAN.zh-CN.md) · [数据](FE_F10_291.results.json) · [程序](../../../tools/codex_assets/f10_snapshot_boundary.py)

[间隔生成器](../../../tests/research/f10_reference/snapshot_interval.cmake) · [评价生成器](../../../tests/research/f10_reference/snapshot_validation_291.cmake)

两轮完全一致。相对 238，两组超一个 ULP 的起声点均从 16 降到 0。纯回声两组各改变 767 个样点，配对波形差的最大绝对值均为 1.862646e-9 以下。严格配对误差单次 27/44、重复 4/44 上升，最大增量 5.05278e-10、5.41499e-10。严格门槛失败。差异符合浮点舍入量级，尚不能推出其他路径或更早起声也受保护。

常规和消毒自检、限定消毒对照、前缀和晚窗通过，237 错误身份被拒。四组 CTest 66、66、61、61 全通过。未进入独立评价。

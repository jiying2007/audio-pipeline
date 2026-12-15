# F10 第 526 至 531 批背景降噪与弱声保真

**保留 528 和 529 作为研究对照，暂不切换生产前端。** 在 522 基础上，528 没有新增失败单项，两背景降噪分别多 0.041 和 0.080 dB。这个差异可复现，未证明有听感收益。首 80 ms 保护仍有 28 个失败，开发总计仍有 31 个视图未通过。

## 结果

[原基线和输入](FE_F10_517_525_RESULTS.zh-CN.md) · [算法](../../../tools/codex_assets/f10_temporal_guard.py) · [流式后级](../../../tests/research/f10_reference/pending_gain.c)。使用相同四名开发说话人的 40 条 FSDD 数字录音，每条两种背景和两档电平。降噪量按原评分窗对 488 计算。每种背景的 80 个视图共享同一段纯背景，不能按 80 个独立噪声样本解释。未使用评价集或新实录。

|合同与实验|普通 /80|弱声 /80|通过 /160 与记录|相对 522 新增失败单项|背景 493 / 494 降噪 dB|
|---|---:|---:|---:|---:|---:|
|522 原始混合|78|51|[129](FE_F10_522.results.json)|基线|3.987 / 5.749|
|[526](FE_F10_526_PLAN.zh-CN.md) 近期正分开关|77|51|[128](FE_F10_526.results.json)|6|4.145 / 6.600|
|[527](FE_F10_527_PLAN.zh-CN.md) 差值高通|78|49|[127](FE_F10_527.results.json)|7|4.557 / 6.666|
|[528](FE_F10_528_PLAN.zh-CN.md) 差值平滑|78|51|[129](FE_F10_528.results.json)|0|4.028 / 5.829|
|[531](FE_F10_531_PLAN.zh-CN.md) 孤立触发缩尾|78|48|[126](FE_F10_531.results.json)|8|4.500 / 6.046|

528 仅对混合差值做跳内三点平滑，边缘复制，未增加原 32 ms 算法延迟。开发两轮摘要一致，相对 500、506、510、512、522 均未丢失视图或单项。只有 528 进入[合成复测](FE_F10_528-synthetic.results.json)，两轮均通过 35/35，摘要一致。合成全段 common 场景 493 和 494 的 raw_db 分别从 3.211、4.635 变为 3.242、4.691，不能和开发评分窗混用。公开录音原始采样率为 8 kHz，高频平滑的代价仍需宽带实录验证。

## 背景残留

[530 诊断合同](FE_F10_530_PLAN.zh-CN.md) · [两轮一致的记录](FE_F10_530.results.json) · [诊断脚本](../../../tools/codex_assets/f10_background_attribution.py)。合成纯背景前段分别与 512 和 528 的所有开发评分窗匹配。按强保护、增加弱保护、再加入平滑混合的顺序计算输出功率增量，占最后总功率的比例如下。该分解依赖加入顺序，不能当作独立声源能量。

|背景|强保护输出|弱保护增量|混合增量|与评分窗重叠的弱触发跳号，从零计|
|---|---:|---:|---:|---|
|493|10.1%|54.1%|35.7%|70、77、84、113|
|494|15.3%|21.7%|63.0%|95|

531 验证了孤立触发缩尾，降噪进一步提高，但丢失 3 个弱声视图。只依靠触发间隔仍不足以区分弱语音和机械背景。下一轮应检查双麦空间差异能否提供额外证据，保留单声道对照。

## C 与 ARM

[529 合同](FE_F10_529_PLAN.zh-CN.md) · [差分记录](FE_F10_529.results.json)。在 525 的 24 位历史上，新增 AP_FE528 显式开启原地差值平滑。Host、ASan/UBSan、ARMv7 QEMU 各 175 条、10,650,624 样点，三端逐例输出相同，各仅 3 个样点偏差 1 LSB，两轮记录摘要一致。每流状态仍为 40,384 B，ARM 目标文件 .text.startup 从 2,884 增至 3,096 B，.rodata 1,552 B，main 静态栈 4,080 B。未计外部库和调用栈，未实测设备 CPU、功耗或延迟。关闭 AP_FE528 重新构建 525，三端逐例记录一致，消毒器二进制摘要发生变化。专项 27 项、原库 MDF 和 NLMS 各 66 项通过，研究后级尚未接入产品。

## 复验

沿用 [525 版本、环境、数据许可与变量](FE_F10_517_525_REPLAY.zh-CN.md)。每轮独立空目录。以下命令从根目录执行。

```sh
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/526.json" --training "$FSDD" --recent
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/527.json" --training "$FSDD" --highpass
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/528.json" --training "$FSDD" --smooth
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/528-synthetic.json" --smooth
python3 -B -m tools.codex_assets.f10_background_attribution "$D" "$B/530.json"
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/531.json" --training "$FSDD" --confirm
python3 -B -m unittest tools.codex_assets.test_f10_causal tools.codex_assets.test_f10_sparse_replay tools.codex_assets.test_f10_dual_window tools.codex_assets.test_f10_learned_guard tools.codex_assets.test_f10_temporal_guard
```

529 在 525 全部编译命令上额外增加 `-DAP_FE528`，差分命令追加 `--fe528`，保留 `--fe522` 和原模型参数。开发读取 passed 与 changes，合成读取 failures，差分读取 passed 和每端 rows。

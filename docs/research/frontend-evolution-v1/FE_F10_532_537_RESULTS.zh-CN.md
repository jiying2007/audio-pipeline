# F10 第 532 至 537 批双麦差分与周期抑制

**建议保留 528 和 529 作为默认研究对照，533 作为可选双麦实验。** 533 在两种共模机械背景上的改善均不足 0.004 dB。开发仍有 31 个失败视图，不能据此推断现场降噪、回声改善或 AISpeech 替换资格。

## 空间证据的限制

[532 合同](FE_F10_532_PLAN.zh-CN.md) · [结果](FE_F10_532.results.json) · [诊断工具](../../../tools/codex_assets/f10_spatial_probe.py)。在已核验的 160 个开发视图中，居中语音等量加到左右两路，加入前后两麦差值最多变动 1 个 PCM 单位。以每种背景 1 至 2 秒内完整的 62 跳为参考，取每段语音首个达到峰值 10% 的样点所在跳和随后四跳。两种背景分别有 188/200、193/200 个弱声起始跳的和差功率比落在背景范围内，普通音量为 64/200、71/200。两轮摘要一致。此结果仅说明这批混合数据不能支撑用单个全频空间比值可靠分离弱声。未测真实双麦相位差及设备运动。

## 配对对照

[实验实现](../../../tools/codex_assets/f10_spatial_mix.py)。开发测试只使用 [528 的开发输入](FE_F10_526_531_RESULTS.zh-CN.md)，沿用 488 对照、原验收和封存范围。给测量工具增加可选的原始双麦输入，旁路 533 后 160 条记录与 528 整份文件 SHA256 相同。下表的丢失数相对 528 计算。

|合同与方法|普通 /80|弱声 /80|通过 /160 与记录|丢失视图 / 单项|背景 493 / 494 降噪 dB|
|---|---:|---:|---:|---:|---:|
|528 原混合|78|51|[129](FE_F10_528.results.json)|基线|4.0282 / 5.8291|
|[533](FE_F10_533_PLAN.zh-CN.md) 双麦高频差分|78|51|[129](FE_F10_533.results.json)|0 / 0|4.0298 / 5.8324|
|[534](FE_F10_534_PLAN.zh-CN.md) 周期频点衰减|6|13|[19](FE_F10_534.results.json)|110 / 229|5.5788 / 7.7427|
|[535](FE_F10_535_PLAN.zh-CN.md) 预测波形抵消|76|50|[126](FE_F10_535.results.json)|5 / 9|3.7799 / 5.6343|
|[536](FE_F10_536_PLAN.zh-CN.md) 抵消能量保护|76|49|[125](FE_F10_536.results.json)|4 / 8|4.1010 / 6.0379|

533 使用左右通道各自的一阶差分，计算差与和的能量比，按该比值在一次和二次三点平滑间插值。输出跳 j 使用原始跳 j−2 的权重，与已有前级和后级各一跳的延迟对齐。开发和[合成](FE_F10_533-synthetic.results.json)各两轮摘要相同。35 个合成视图均通过，484、485 的 noise 场景 raw_db 分别提高 0.480、0.200 dB，493、494 的 common 场景仅提高 0.001、0.002 dB。两个噪声种子不能代表广泛的设备工况。

534 直接压低历史相位稳定频点，同频语音也会受损。535 在纯音骤停测试中继续注入历史波形，536 避免该问题，仍未满足单项无损要求。三者均未进入合成晋级。额外诊断使用 extra 的两种完整纯背景，取 spectral 输出经各版处理，丢弃前 34 跳，计算一阶差分中每个跳边界处的标准差与全部差分标准差之比。528 为 1.242、1.123，534 为 1.369、1.391，535 为 1.352、1.280，536 为 1.263、1.222。无重叠频域处理有边界突变风险，该诊断不代表听感评分。

## 流式数值验证

[537 实测记录](FE_F10_537.results.json)。Host、ASan/UBSan 和 ARMv7 QEMU 各 175 例，两轮文件摘要一致。每端仅 3 个样点偏差 1 LSB，三端输出逐条一致，拒绝 1、1023、1025、2047、2049 字节截断输入。关宏重建 529 后三端逐条记录与原结果一致。

相对 529，每流状态从 40,384 变为 40,400 B，距 48 KiB 上限余 8,752 B。ARM 目标文件 .text.startup 从 3,096 增至 3,208 B，.rodata 仍为 1,552 B。测试程序 main 静态栈从 4,080 增至 5,104 B，包括增加的两路输入缓存，不含外部库调用栈。算法延迟保持 32 ms，未在物理设备上测 CPU、时延或功耗。专项测试 30 项及原库 MDF、NLMS 各 66 项通过。

## 复验

沿用 [529 的工具链、变量与 FSDD 来源](FE_F10_526_531_RESULTS.zh-CN.md)。每轮使用独立输出目录。未读取 489、497、501 或预留说话人数据。

```sh
python3 -B -m tools.codex_assets.f10_spatial_probe "$D" "$FSDD" "$B/532.json"
python3 -B -m tools.codex_assets.f10_spatial_mix "$D" "$B/control.json" --training "$FSDD" --bypass
python3 -B -m tools.codex_assets.f10_spatial_mix "$D" "$B/533.json" --training "$FSDD"
python3 -B -m tools.codex_assets.f10_spatial_mix "$D" "$B/533-synthetic.json"
python3 -B -m tools.codex_assets.f10_spatial_mix "$D" "$B/534.json" --training "$FSDD" --tonal
python3 -B -m tools.codex_assets.f10_spatial_mix "$D" "$B/535.json" --training "$FSDD" --predict
python3 -B -m tools.codex_assets.f10_spatial_mix "$D" "$B/536.json" --training "$FSDD" --guarded
python3 -B -m unittest tools.codex_assets.test_f10_causal tools.codex_assets.test_f10_sparse_replay tools.codex_assets.test_f10_dual_window tools.codex_assets.test_f10_learned_guard tools.codex_assets.test_f10_temporal_guard tools.codex_assets.test_f10_spatial_mix
```

[537 合同](FE_F10_537_PLAN.zh-CN.md) · [研究后级](../../../tests/research/f10_reference/pending_gain.c) · [差分校验](../../../tools/codex_assets/f10_pending_check.py)。为 529 的三端编译命令和目标文件编译命令加 `-DAP_FE533`，差分命令另加 `--fe533`，其余参数保留。宏开启后每条记录依次为前级单声道、参考、原左、原右各 256 个小端 int16，共 2048 字节。宏关闭时仍用 1024 字节格式。

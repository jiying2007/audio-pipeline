# F10 第 507 至 511 批起声保护与 C 验证

**保留 510 作研究对照，未达到替换条件。** 在同一批 160 个开发视图上，相对第 506 批，510 仅新增 1 个普通音量视图，弱声通过数持平。没有用评价数据决定配置，也未重新开启设备录音。第 489、497、501 批历史失败保持有效。

## 结果与判定

|预注册与数据|方法|算法延迟|普通 / 80|弱声 / 80|总计 / 160|相对 506 丢失视图 / 单项|
|---|---|---:|---:|---:|---:|---:|
|[506](FE_F10_506.results.json)|连续两跳确认|32 ms|71|26|97|基线|
|[507](FE_F10_507_PLAN.zh-CN.md) · [记录](FE_F10_507.results.json)|长短窗同带同时确认|32 ms|71|27|98|0 / 2|
|[508](FE_F10_508_PLAN.zh-CN.md) · [记录](FE_F10_508.results.json)|长窗或短窗连续确认|32 ms|75|49|124|0 / 1|
|[509](FE_F10_509_PLAN.zh-CN.md) · [记录](FE_F10_509.results.json)|再加一跳线性淡入|48 ms|75|53|128|1 / 2|
|[510](FE_F10_510_PLAN.zh-CN.md) · [记录](FE_F10_510.results.json)|连续确认加当前跳强证据|32 ms|72|26|98|0 / 0|

单项丢失指原已满足的检查变为失败，原视图可能已因其他检查不合格。四组开发结果均有两轮逐字节相同的记录。507 和 508 在已有失败视图上增加了损失。509 即使通过数最高，也多丢了一条弱声起始检查。只有 510 相对 500 和 506 都无单项回退且有新增。其[合成验证](FE_F10_510-synthetic.results.json)两轮 35 个视图全过。开发语音尚有 62 个视图失败，未达到 160/160。

510 的普通音量恢复 1 个起声视图；弱声中另有 1 个视图恢复整段投影和 SI-SDR，但首 80 ms 仍未通过。弱声仍有 54 个起声、32 个全段投影、12 个 SI-SDR 失败，计数存在重叠。当前证据支持对起声与整段分别验收。没有新的独立语音或真实设备的相对优势证据。

## 数值与资源

[511 合同](FE_F10_511_PLAN.zh-CN.md) · [记录](FE_F10_511.results.json) · [探针](../../../tests/research/f10_reference/pending_gain.c)。默认关闭 AP_FE510。显式启用后共用 256 点频谱，保存 32 跳内各 53 个频点及总功率，以三频点连续两跳或单跳强证据触发。每路状态从 41,496 增加到 48,600 字节，距 48 KiB 上限还剩 552 字节。该数值不含线程栈或前级回声估计。额外缓存仍为 256 样点。

主机、ASan/UBSan、Cortex-A7 QEMU 各完成 15 个合成与异常边界输入、160 个开发语音视图以及 3 个截断长度反例。每端比较 10,650,624 个样点，3 个相对 Python 偏差 1 LSB，其他相同。主机与 ARM 输出摘要逐例相同。两轮完整记录 SHA-256 均为 3557ed2e3d6ce311049a673e78ad810f1d389b690c497fa426f1e7cb078ec852。关闭开关复测 502，三端原 15 例逐项一致，主机普通和 ARM 二进制摘要也一致，消毒构建二进制摘要有变化。未测完整链 ARM 周期、功耗、热或同机听感。

## 复验

沿用[第 491 至 506 批说明](FE_F10_491_506_REPLAY.zh-CN.md)的变量、工具链和输入身份。开发语音为 [Jakobovski 等 FSDD](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)，[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)，只取 434 已指定的训练索引 5 前四名开发说话人。两种背景和两种音量，先验证 506 输入及 488 输出摘要，拒绝身份漂移。未分发音频及 SDK。

```sh
python3 -B -m tools.codex_assets.f10_dual_window "$D" "$B/507.json" --training "$FSDD"
python3 -B -m tools.codex_assets.f10_dual_window "$D" "$B/508.json" --training "$FSDD" --union
python3 -B -m tools.codex_assets.f10_dual_window "$D" "$B/509.json" --training "$FSDD" --union --fade
python3 -B -m tools.codex_assets.f10_dual_window "$D" "$B/510.json" --training "$FSDD" --immediate
python3 -B -m tools.codex_assets.f10_dual_window "$D" "$B/510-synthetic.json" --immediate
python3 -B -m unittest tools.codex_assets.test_f10_causal tools.codex_assets.test_f10_sparse_replay tools.codex_assets.test_f10_dual_window
```

为 511 另建构建目录 B，在 502 的三个编译命令中均加 `-DAP_FE510`，再运行以下命令。默认 502 的不带宏版本须在另一目录构建。定向用例 16/16，原库 Release MDF、NLMS 各 66/66。程序退出零仅代表生成记录，开发结果查看 passed 和 changes，合成结果查看 failures。

```sh
python3 -B -m tools.codex_assets.f10_pending_check "$B" "$QEMU" "$B/511.json" --fe510-training "$FSDD"
```

# 第 517 至 525 批复验

沿用 [512 的输入许可、版本、变量和工具链](FE_F10_512_516_REPLAY.zh-CN.md)。以仓库根目录为起点。每次运行使用独立的空目录 B。仅开发者四人、索引 5 的 40 条 FSDD 录音参与开发，模型来自冻结的 512 合成训练。不要将其他说话人或评价索引代入。

```sh
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/517.json" --training "$FSDD"
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/518.json" --training "$FSDD" --single
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/519.json" --training "$FSDD" --accumulate
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/520.json" --training "$FSDD" --brief
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/521.json" --training "$FSDD" --blend
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/522.json" --training "$FSDD" --fade
python3 -B -m tools.codex_assets.f10_temporal_guard "$D" "$B/522-synthetic.json" --fade
python3 -B -m unittest tools.codex_assets.test_f10_causal tools.codex_assets.test_f10_sparse_replay tools.codex_assets.test_f10_dual_window tools.codex_assets.test_f10_learned_guard tools.codex_assets.test_f10_temporal_guard
```

读取 passed、changes 及合成 failures。使用 [514 构建命令](FE_F10_512_516_REPLAY.zh-CN.md) 编译三端后级和 ARM 目标文件，保留 AP_FE510、AP_FE512，并为每条编译命令增加以下选项。

|版本|附加编译参数|
|---|---|
|523|`-DAP_FE522 -DAP_FE_HISTORY_BITS=16`|
|524|`-DAP_FE522`|
|525|`-DAP_FE522 -DAP_FE_HISTORY_BITS=24`|

```sh
python3 -B -m tools.codex_assets.f10_pending_check "$B" "$QEMU" "$B/result.json" --fe510-training "$FSDD" --fe512 "$D/FE_F10_512model.results.json" --fe522
```

523 应写出 passed=false 并返回非零。对 499 定位时，仅在独立主机诊断副本的 learned_score 返回前用 `fprintf(stderr, "%.12g\n", logit);` 观察分数，不将诊断程序用于正式差分。用 transitions(499) 产生输入，经 front 得单声道，每跳 256 个样点后接等长参考，小端 int16。首个分数对应从零计数的第 33 跳。对齐三种精度的分数符号并检查输出差大于 1 的跳号。

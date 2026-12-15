# 第 512 至 516 批离线复验

仓库根目录，基线 e2a8eb61588e022c4fc5d68594fa42f75563c655 加本轮研究文件。沿用[第 507 至 511 批输入角色](FE_F10_507_511_RESULTS.zh-CN.md)与[工具链和本地变量约定](FE_F10_491_506_REPLAY.zh-CN.md)。D 指向 docs/research/frontend-evolution-v1，B 指向可写空目录，FSDD 为已核验压缩包。主机使用 Python 3.8、NumPy 1.24.4、GCC 9.4，ARM 仿真使用 Linaro GCC 6.3.1 和 qemu-arm-static。全部为技术研究，不使用设备。运行两轮时选择不同的输出目录。

## 模型与开发评价

模型只从本地生成信号拟合，不读取录音。开发复验使用 [Jakobovski 等 FSDD](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)，[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)，第 434 批清单中索引 5 的四名开发说话人。40 条录音经过两倍线性插值、两种峰值、两种合成背景处理，校验 506 的输入和 488 的输出后才计入对照。仅本地短时处理，不分发波形。489、497、501 及两名预留说话人禁止用于调参。

```sh
python3 -B -m tools.codex_assets.f10_learned_guard "$D" "$B/model.json" --fit
python3 -B -m tools.codex_assets.f10_learned_guard "$D" "$B/onset.json" --fit --onset
sha256sum "$B/model.json" "$B/onset.json"
python3 -B -m tools.codex_assets.f10_learned_guard "$D" "$B/512.json" --model "$B/model.json" --training "$FSDD"
python3 -B -m tools.codex_assets.f10_learned_guard "$D" "$B/513.json" --model "$B/onset.json" --training "$FSDD"
python3 -B -m tools.codex_assets.f10_learned_guard "$D" "$B/512-synthetic.json" --model "$B/model.json"
python3 -B -m unittest tools.codex_assets.test_f10_causal tools.codex_assets.test_f10_sparse_replay tools.codex_assets.test_f10_dual_window tools.codex_assets.test_f10_learned_guard
```

核对模型与 [512](FE_F10_512model.results.json)、[513](FE_F10_513model.results.json) 的摘要。模型头文件含顺序一致的 float 常量，单元测试逐值校验。开发通过数读 passed，新丢项读 changes。合成结果读 failures。进程退出零仅表示统计已完成。历史模型和波形摘要绑定运行环境，浮点差异须复核，不修改门槛。

## C 和 ARM

以下为 514。515 在每条编译命令中追加 `-DAP_FE_HISTORY_BITS=24`，516 改为 `-DAP_FE_HISTORY_BITS=16`。这两个精度仅控制历史功率的高位保存，模型权重、当前帧和输出 PCM 精度不变。每种配置独立构建目录。511 回归去掉 AP_FE512 和校验命令的 --fe512 参数及其路径。

```sh
cc -Isrc -std=c11 -Wall -Wextra -Werror -O2 -DAP_FE510 -DAP_FE512 tests/research/f10_reference/pending_gain.c src/dsp/ap_fft.c -lm -o "$B/gain"
cc -no-pie -fsanitize=address,undefined -fno-sanitize-recover=all -Isrc -std=c11 -Wall -Wextra -Werror -O2 -DAP_FE510 -DAP_FE512 tests/research/f10_reference/pending_gain.c src/dsp/ap_fft.c -lm -o "$B/gain-san"
"$CC_ARM" -static -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -Isrc -std=c11 -Wall -Wextra -Werror -O2 -DAP_FE510 -DAP_FE512 tests/research/f10_reference/pending_gain.c src/dsp/ap_fft.c -lm -o "$B/gain-arm"
"$CC_ARM" -std=c11 -O2 -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -Isrc -DAP_FE510 -DAP_FE512 -fstack-usage -c tests/research/f10_reference/pending_gain.c -o "$B/guard.o"
arm-linux-gnueabihf-size -A "$B/guard.o"
python3 -B -m tools.codex_assets.f10_pending_check "$B" "$QEMU" "$B/result.json" --fe510-training "$FSDD" --fe512 "$D/FE_F10_512model.results.json"
```

汇总每端 15 条控制输入与 160 条开发语音，另拒绝 1、1023、1025 字节的截断记录。每跳输入前级单声道 256 样点和参考 256 样点，首跳输出零。阈值为单路状态不超过 48 KiB、逐样点绝对差不超过 1 LSB。一致性通过不授予声学、性能或发布资格。目标文件不包含 FFT、数学库和调用方。

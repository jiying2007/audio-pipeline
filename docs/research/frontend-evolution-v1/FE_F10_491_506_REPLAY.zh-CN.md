# 第 491 至 506 批复验说明

参见 [484 至 490 输入和工具链](FE_F10_484_490_RESULTS.zh-CN.md)。主仓基线 e2a8eb61588e022c4fc5d68594fa42f75563c655 加本轮研究文件，Python 3.8、NumPy 1.24.4。使用仓库根目录和已有空目录 B，D 设为 docs/research/frontend-evolution-v1。每个命令取表中对应选项，输出文件另取新名。所有实验在研究目录或离线工具中运行，不改变生产默认值。程序生成记录后检查 failures、passed、lost_items 等，单纯退出零不能代表晋级。

## 合成回放

```sh
python3 -B -m tools.codex_assets.f10_causal_fit "$D/FE_F10_490.results.json" "$B/491.json"
python3 -B -m tools.codex_assets.f10_stationary "$D/FE_F10_488.results.json" "$B/493.json"
python3 -B -m tools.codex_assets.f10_joined "$D" "$B/498.json"
python3 -B -m unittest tools.codex_assets.test_f10_causal tools.codex_assets.test_f10_sparse_replay
```

|实验|相对上面命令的追加参数|
|---|---|
|492 / 494 / 495|对 491 分别追加 `--parallel-fit`、`--parallel-fit --smooth`、`--parallel-fit --smooth --steps 24`|
|496|对 493 追加 `--robust`|
|499 / 500|对 498 分别追加 `--protect`、`--pending`|

记录中 490、491 也是复杂声路用的随机种子，勿与批号混淆。500 的 35 个视图为 18 原场景、6 复杂声路、6 共模与持续元音、1 偏轴、4 重启。评估按流固定延迟对齐，500 共 512 采样点。训练只用过去区间。前缀测试覆盖未看到后续数据时的输出一致性。未验证硬件端到端延迟。

## 公开语音

沿用 [Jakobovski 等 FSDD](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)，[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。FSDD 为本地已核验 ZIP，QEMU 与 vendor 见 484。临时重采样与混音只在本地处理，结果仅含摘要和指标。测试索引 3、4 各一次，禁止用其结果选参或当作全新说话人。复核已有记录时不重新选择候选。497 和 501 使用不同语音，不支持配对增益结论。

```sh
python3 -B -m tools.codex_assets.f10_onset_eval "$FSDD" "$B/vendor" "$QEMU" "$B/497.json"
python3 -B -m tools.codex_assets.f10_onset_eval "$FSDD" "$B/vendor" "$QEMU" "$B/501.json" --pending
python3 -B -m tools.codex_assets.f10_band_guard "$D" "$B/503.json" --training "$FSDD"
```

503 使用 434 已指定的训练索引 5 前四人，后两人封存。504、505、506 分别在 503 上追加 `--hops 2`、`--short`、`--short --confirm`。去掉训练参数将执行合成回归。500/503/505/506 的总输出延迟为 32 ms，504 为 48 ms。判定要求背景降幅至少 3 dB、SI-SDR 下降不超过 0.3 dB、全段和首 80 ms 投影幅度下降均不超过 1 dB，不能反相、静音或增加削波。每条数字取绝对幅度首次到末次达到峰值 10% 之间的区间。弱声样本的噪声可影响投影，不能据此等同真人听感。

## 独立 C 模块

CC_ARM 为 Linaro 6.3.1 arm-linux-gnueabihf-gcc。输入每记录为 256 点单声道前级输出以及 256 点播放参考，输出为上一跳，首跳为零。结构体含变换工作区，各流独立。工具不打包第三方 SDK、模型、ZIP、录音或仿真器。

```sh
cc -Isrc -std=c11 -Wall -Wextra -Werror -O2 tests/research/f10_reference/pending_gain.c src/dsp/ap_fft.c -lm -o "$B/gain"
cc -no-pie -fsanitize=address,undefined -fno-sanitize-recover=all -Isrc -std=c11 -Wall -Wextra -Werror -O2 tests/research/f10_reference/pending_gain.c src/dsp/ap_fft.c -lm -o "$B/gain-san"
"$CC_ARM" -static -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -Isrc -std=c11 -Wall -Wextra -Werror -O2 tests/research/f10_reference/pending_gain.c src/dsp/ap_fft.c -lm -o "$B/gain-arm"
python3 -B -m tools.codex_assets.f10_pending_check "$B" "$QEMU" "$B/502.json"
```

502 只移植 500 的后级保护。前级带 24 步求解的回声估计仍是 Python 离线原型，不能将 C 后级的资源计入整链预算。

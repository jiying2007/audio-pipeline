# 真实语音 VAD 参考对照（WebRTC VAD mode 3，2026-12-18，远端 aiot22）

> 结论先行：在 20 例真实语音上，把 WebRTC VAD（2.0.10，mode 3，20 ms 帧）作为**参考 VAD**（非人工 ground truth），基线 VAD（`default` profile trace）与参考的一致性偏低：
> - 干净真实语音：F1 中位 **0.611**（最低 0.541）、召回中位 0.582、FPR 中位 **0.407**（最高 0.634）；
> - 10 dB 噪声真实语音：F1 中位 **0.502**（最低 0.227）、召回中位 0.424、FPR 中位 0.397（最高 0.502）。
> 这说明合成纯音语料上的 VAD 结论（P2_C7/C10）同样不能迁移到真实语音；真实域 VAD 需要在独立标注上重建。

- 前置：[REAL_SPEECH_SMOKE](REAL_SPEECH_SMOKE_20261218.zh-CN.md)、[P2_C10](P2_C10_PRE_AGC_VAD_20261218.zh-CN.md)
- 证据：`docs/research/baselines/20261218-real/real-vad-vs-webrtc.json`、`real_vad_eval.py.txt`
- 局限：WebRTC VAD 是参考实现而非标注真值；mode 3 偏严格，FPR 高可能来自参考漏标或基线 hangover 过长。数字用于定位问题，不作验收门槛。

## 1. 方法

- 输入：真实语料 `mic.pcm`（16 kHz 单声道，20 例）。
- 参考：`webrtcvad.Vad(3)`，20 ms 帧（320 样本），与处理器 trace 的 20 ms 帧逐帧对齐。
- 被测：`build-p1/ap_process_pcm`，`--capture-profile default --capture-only`，取 trace `vad_active`。
- 指标：帧级 F1 / precision / recall / FPR（与参考标签比较）。

## 2. 结果（按场景汇总）

| 场景 | F1 中位 | F1 最低 | 召回中位 | FPR 中位 | FPR 最高 |
|---|---:|---:|---:|---:|---:|
| `real-speech-clean` | 0.611 | 0.541 | 0.582 | 0.407 | 0.634 |
| `real-speech-noisy-10db` | 0.502 | 0.227 | 0.424 | 0.397 | 0.502 |

逐例（F1 / recall / FPR）：

| case | F1 | recall | FPR |
|---|---:|---:|---:|
| real-clean-00 | 0.541 | 0.457 | 0.404 |
| real-clean-01 | 0.730 | 0.684 | 0.389 |
| real-clean-02 | 0.582 | 0.467 | 0.206 |
| real-clean-03 | 0.640 | 0.562 | 0.297 |
| real-clean-04 | 0.769 | 0.739 | 0.514 |
| real-clean-05 | 0.547 | 0.602 | 0.634 |
| real-clean-06 | 0.549 | 0.443 | 0.293 |
| real-clean-07 | 0.730 | 0.787 | 0.500 |
| real-clean-08 | 0.561 | 0.517 | 0.441 |
| real-clean-09 | 0.680 | 0.628 | 0.410 |
| real-noisy10-00 | 0.477 | 0.415 | 0.367 |
| real-noisy10-01 | 0.512 | 0.433 | 0.452 |
| real-noisy10-02 | 0.441 | 0.339 | 0.260 |
| real-noisy10-03 | 0.520 | 0.449 | 0.326 |
| real-noisy10-04 | 0.731 | 0.712 | 0.474 |
| real-noisy10-05 | 0.249 | 0.234 | 0.502 |
| real-noisy10-06 | 0.512 | 0.404 | 0.209 |
| real-noisy10-07 | 0.496 | 0.487 | 0.473 |
| real-noisy10-08 | 0.227 | 0.174 | 0.346 |
| real-noisy10-09 | 0.508 | 0.459 | 0.428 |

## 3. 解读

1. 干净真实语音上基线 VAD 的 FPR 中位 0.407、召回 0.582，两端同时不好；这与 P2_C7 在合成语料上看到的“概率不可分”一致，但成因在真实语音上需重新诊断（`noise_rms` 初始 −60 dBFS、NS/AGC 电平域、hangover 8/6 都可能贡献）。
2. 10 dB 噪声下进一步掉到 F1 中位 0.502、最低 0.227，说明现有 VAD 在真实噪声语音上不可用。
3. 下一步：安装并跑 Silero VAD 或人工标注一小批真实语音作第二参考；在参考一致的前提下，再做 VAD 新候选（需新身份，不复用 I010 权威）。

## 4. 证据绑定

| 文件 | 字节 | sha256 |
|---|---:|---|
| `real-vad-vs-webrtc.json` | 5455 | `10774a645a324cf759ed2e2a231da6dc85f5b78ec77059c19bdc7d3901830368` |
| `real_vad_eval.py.txt` | 3251 | `9439644e28ee44ebca117cf0d2725df2b8c8533e32db50091edd3cbae6e20d99` |

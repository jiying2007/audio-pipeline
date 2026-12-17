# P1 外部对照：SpeexDSP 离线 A/B（2026-12-17）

> 用途：回答“产品默认链是不是最差的”。取 `xiph/speexdsp` master，用最小 CLI 包装器接入同一套语料与评测脚本，做同输入离线对照。

- 来源：`git clone --depth 1 https://github.com/xiph/speexdsp.git`，autotools 静态构建（`./autogen.sh && ./configure --disable-shared --enable-static && make -j4`）。
- 包装器：`docs/research/baselines/20261217-smoke/speex_proc.c.txt`（160 样本帧、2000-tap AEC、`SPEEX_PREPROCESS_SET_DENOISE=1`、无 VAD/AGC 调参、声明算法延迟 0 ms）；二进制 sha256 `c61c7fa82331d2c0…`。
- 口径：同一批 `corpus-{1307,2307,3307}`、同一 `run_validation.py` 与 PESQ/STOI/DNSMOS 脚本。Speex 包装器不产出 VAD trace，**VAD 指标不可比**；未调参 ⇒ 属于“外部下限参考”，不是产品级公平对照。
- 证据：`docs/research/baselines/20261217-smoke/speex-evidence.json`。

## 1. 结果（三 seed）

| 指标 | 产品默认 1307 / 2307 / 3307 | SpeexDSP 1307 / 2307 / 3307 |
|---|---:|---:|
| `pass_rate` | 1.000 / 1.000 / 1.000 | **0.778** / 0.778 / 0.778 |
| median ERLE (dB) | **35.88** / **28.45** / **29.45** | 27.10 / 27.27 / 27.19 |
| median 近端 SI-SDR 改善 (dB) | **−3.31** / **−3.48** / **−3.63** | −9.88 / −9.82 / −9.79 |
| p10 近端 SI-SDR 改善 (dB) | **−19.79** / **−19.94** / **−19.64** | −74.00 / −71.26 / −72.93 |
| p10 纯噪段抑制 (dB) | **−0.73** / **−1.11** / **−1.10** | −17.00 / −16.97 / −16.98 |
| PESQ-WB 中位 | 1.0405 / 1.0380 / **1.0463** | 1.0890 / 1.0890 / 1.1216 |
| STOI 中位 | **0.5437** / **0.5200** / **0.5496** | 0.5195 / 0.5043 / 0.5038 |
| DNSMOS OVR 中位 | 1.685 / **1.677** / **1.671** | 1.646 / 1.840 / 1.735 |
| `clean-capture` PESQ | **1.9085** / **1.8462** / **1.8563** | **3.9638** / **3.9708** / **3.9556** |
| `clean-capture` STOI | 0.6268 / 0.6091 / 0.6086 | 0.6676 / 0.6575 / **0.6731** |

## 2. 结论

1. **产品的 AEC/NS 基础能力不是最弱环节**：ERLE、近端 SI-SDR 尾部、纯噪段抑制稳定性都明显优于未调参 SpeexDSP（p10 噪声抑制 −1 dB vs −17 dB）。
2. **差距集中在干净近端透明性**：`clean-capture` 输入 PESQ 4.6439，Speex 输出 3.96–3.97，产品输出仅 1.85–1.91。结合 `P2_CLEAN_CAPTURE_DIAGNOSIS_20261217.zh-CN.md` 的阶段归因，问题出自产品前端 NS+AGC 叠加，而非 AEC 本身。
3. **两者整体 PESQ 都只有约 1.0–1.1**：smoke 语料本身噪声/回声压力大（输入 PESQ 中位 1.12–1.18）。外部对照不能掩盖产品的近端失真，也不能把整体 PESQ 低归因于单一实现。
4. **限制与后续**：Speex 包装器使用默认参数、声明延迟 0 ms、无 VAD trace；下一步需按 20 ms 延迟口径调参并做同延迟比较，再决定是否纳入正式门槛。

## 3. 其余外部对照状态

| 对照 | 状态 | 阻塞 |
|---|---|---|
| WebRTC AEC3 | NOT_RUN | 依赖 Chromium/gn 构建栈，需专门环境 |
| RNNoise | **DONE（离线最小对照，无 AEC）** | 见 `EXTERNAL_COMPARISON_RNNOISE_20261217.zh-CN.md` |
| DeepFilterNet2 | NOT_RUN | Rust + 模型依赖重，需 GPU/CPU RTF 口径 |
| AISpeech 实机 A/B | NOT_RUN | 无授权版本与设备路由 |

> 已验证远端 `aiot22` 可访问 GitHub/PyPI，后续外部对照的源码获取不再是阻塞项。

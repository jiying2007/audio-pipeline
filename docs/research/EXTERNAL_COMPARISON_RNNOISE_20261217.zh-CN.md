# P1 外部对照：RNNoise 离线 A/B（2026-12-17）

> 用途：与 SpeexDSP 同法，取 `xiph/rnnoise` master 做同输入离线对照；与产品默认、SpeexDSP 三方并列。

- 来源：`git clone --depth 1 https://github.com/xiph/rnnoise.git`，autotools 静态构建。
- 包装器：`docs/research/baselines/20261217-smoke/rnnoise_proc.c.txt`（480 样本帧、默认模型、无 AEC）；二进制 sha256 `ce6d97b4051a73a7…`。
- **延迟口径**：实测输出相关峰在约 500 样本（≈31 ms）处；包装器向评测器声明 `algorithmic_latency_ms=31`。若不声明，评测器按 0 ms ±3 ms 搜索，`clean-capture` STOI 被错估为 0.254（声明后 0.532），PESQ 因自带对齐基本不受影响。这是 E3“profile/实现相关延迟”问题的又一例证。
- 证据：`docs/research/baselines/20261217-smoke/rnnoise-evidence.json`。

## 1. 三方结果（三 seed）

| 指标 | 产品默认 | SpeexDSP | RNNoise |
|---|---:|---:|---:|
| `pass_rate` | 1.000 / 1.000 / 1.000 | 0.778 / 0.778 / 0.778 | 0.741 / 0.741 / 0.741 |
| median ERLE (dB) | **35.88 / 28.45 / 29.45** | 27.10 / 27.27 / 27.19 | −0.16 / −0.15 / −0.15（无 AEC） |
| median 近端 SI-SDR 改善 (dB) | **−3.31 / −3.48 / −3.63** | −9.88 / −9.82 / −9.79 | −4.11 / −3.97 / −4.09 |
| PESQ-WB 中位 | 1.0405 / 1.0380 / 1.0463 | 1.089 / 1.089 / 1.122 | 1.0832 / 1.0864 / 1.0769 |
| STOI 中位 | **0.5437 / 0.5200 / 0.5496** | 0.520 / 0.504 / 0.504 | 0.406 / 0.397 / 0.384 |
| DNSMOS OVR 中位 | 1.685 / 1.677 / 1.671 | 1.646 / 1.840 / 1.735 | 1.390 / 1.377 / 1.367 |
| `clean-capture` PESQ | 1.909 / 1.846 / 1.856 | 3.964 / 3.971 / 3.956 | **4.620 / 4.618 / 4.627**（输入 4.644） |
| `clean-capture` STOI | **0.627 / 0.609 / 0.609** | 0.668 / 0.658 / 0.673 | 0.532 / 0.545 / 0.557 |

## 2. 结论

1. **RNNoise 的干净近端 PESQ 4.62 已接近透传 4.64**，与 SpeexDSP 的 3.96 一起证明：产品 1.85–1.91 的近端透明性缺陷不是算法类别的必然代价，而是当前 NS+AGC 组合的实现问题（与 P2 归因一致）。
2. **激进抑制的代价明显**：RNNoise 的 STOI 中位 0.38–0.41、DNSMOS OVR 1.37–1.39，均低于产品与 SpeexDSP；不能只看 PESQ。
3. **RNNoise 无 AEC**：ERLE≈0、render 相关 reduction≈0，不能替代回声消除对照；它的角色是 NS 上限参考。
4. **三个实现的整体 PESQ 中位都在 1.04–1.12**，smoke 语料下没有明显领先者。真正可区分的是近端透明性（`clean-capture`）与尾部鲁棒性（p10 SI-SDR / 噪声抑制）。
5. 限制：RNNoise 包装器无 VAD trace、无 AEC、未调参；属于外部下限/上限参考，非产品级公平对照。

## 3. 剩余外部对照

| 对照 | 状态 | 阻塞 |
|---|---|---|
| WebRTC AEC3 | NOT_RUN | 需 Chromium/gn 构建栈 |
| DeepFilterNet2 | NOT_RUN | Rust + 模型依赖重，需 RTF 口径 |
| AISpeech 实机 A/B | NOT_RUN | 无授权版本与设备路由 |

# P2-C12：VAD 门控 AGC 增益提升（vad-gated-agc-increase-v1，2026-12-18，远端 aiot22）

> 结论先行：**方向正确但不足，保留为研究候选（未合入）。** 把 VAD 移到 AGC 之前观测，并只在 `vad_active` 为真时允许 AGC 提升增益（噪声帧冻结当前增益，不再被抬向 target）：
> - 合成三 seed 回归门违规 **4/5/4 → 3/4/3**：`p10_noise_only_attenuation_db` 违规消失，`p10 SI-SDR` −19.79/−19.94/−19.64 → **−18.41/−18.79/−18.62**；但 `median SI-SDR` 仍为 −3.31/−3.48/−3.63（AGC 在语音段内的时变增益仍在损伤），VAD 仍不过。
> - 真实语音（20 例）：干净 STOI 0.923→**0.944**、PESQ 2.720→2.794；10 dB 噪声 STOI 0.540→**0.579**、PESQ 1.154 持平；整体 STOI 0.745→**0.787**、DNSMOS OVR 2.253→**2.484**。

- 前置：[P2_C10](P2_C10_PRE_AGC_VAD_20261218.zh-CN.md)、[REAL_TUNING_SWEEP](REAL_TUNING_SWEEP_20261218.zh-CN.md)
- 证据：`docs/research/baselines/20261218-real/c12-gate-*.json`、`real-ext-c12.json`、`c12-vad-gated-agc.patch`

## 1. 改动（patch 见证据）

`src/core/ap_pipeline.c`：

1. VAD 处理块移到 `ap_agc_process_controlled` 之前（与 C10 相同的 pre-AGC 观测；`ns-isolated` 无 AGC 故逐帧恒等）；
2. AGC 增益提升条件从 `!(far_end_active && !double_talk_active)` 改为 `!(far_end_active && !double_talk_active) && (!AP_HAS_STAGE(VAD) || vad_active)`；
3. 不改 `ap_vad.c` 阈值/状态机，不改 `agc-isolated` 行为（无 VAD stage 时保持历史逻辑）。

构建：`build-c12/ap_process_pcm`（Release，`AP_STRICT_WARNINGS=ON`），sha256 `149ca34c…`。

## 2. 合成回归门（policy `validation-baseline-draft-v1`）

| seed | 基线违规 | C12 违规 | 变化 |
|---|---:|---:|---|
| 1307 | 4 | **3** | 纯噪抑制违规消失；p10 SI-SDR −19.79→−18.41；median SI-SDR −3.31 不变 |
| 2307 | 5 | **4** | 纯噪抑制违规消失；p10 SI-SDR −19.94→−18.79；median −3.48 不变 |
| 3307 | 4 | **3** | 纯噪抑制违规消失；p10 SI-SDR −19.64→−18.62；median −3.63 不变；minF1 0.7636→0.7625 |

剩余违规：`min_median_near_si_sdr_improvement_db`（三 seed）、`max_vad_false_positive_rate`（三 seed）、2307 `min_vad_f1`（0.6462）。

对照实验（C13，`agc-no-boost-v1`，未单独入仓）：仅把 `allow_gain_increase` 恒置 0（不移动 VAD），同样得到 3/4/3 条违规，`p10 SI-SDR` −17.65/−17.69/−17.42、`median SI-SDR` 仍为 −3.31/−3.48/−3.63。说明剩余 median SI-SDR 损伤来自 NS（而非 AGC 增益提升），C12 的 VAD 门控收益主要在纯噪抑制与真实语音 STOI。

## 3. 真实语音（20 例）

| 指标 | 基线 median | C12 median | 输入 median |
|---|---:|---:|---:|
| PESQ-WB | 1.8578 | 1.8552 | 2.9034 |
| STOI | 0.7452 | **0.7870** | 0.8306 |
| DNSMOS OVR | 2.253 | **2.484** | 2.633 |
| DNSMOS SIG / BAK / P808 | 3.290 / 2.542 / 2.689 | 3.333 / 2.959 / 2.711 | 3.469 / 3.004 / 2.695 |

按场景：

| 场景 | 基线 PESQ / STOI | C12 PESQ / STOI |
|---|---:|---:|
| `real-speech-clean` | 2.720 / 0.923 | **2.794 / 0.944** |
| `real-speech-noisy-10db` | 1.154 / 0.540 | 1.154 / **0.579** |

## 4. 解读与下一步

1. 门控 AGC 提升确实消除了“噪声段被 AGC 抬升”导致的纯噪抑制违规，并改善真实语音 STOI/DNSMOS，证明该机制有效；
2. 但 `median SI-SDR` 仍为负：问题变成 **语音段内 AGC 的时变增益**（每次增益变化都改变波形尺度），以及 VAD 本身在真实/合成两域都不可靠；
3. 下一步候选（新身份）：在 VAD 门控基础上，把 AGC 从“逐帧追 target”改为“慢速/平滑增益 + 只在噪声段冻结”，或把 AGC 移出默认 capture 链由产品层决定；同时 VAD 需先在真实语音参考标注上重做（见 [REAL_VAD_REFERENCE](REAL_VAD_REFERENCE_20261218.zh-CN.md)）。

## 5. 证据绑定

| 文件 | 字节 | sha256 |
|---|---:|---|
| `c12-vad-gated-agc.patch` | 1984 | `229efaae2d8c9b88602dd328403b33c115a518fff88494e401e5bb6c4f2f85af` |
| `c12-gate-1307.json` | 66048 | `610b0aca1d1307693f5522af13077c832a5576263dc3fd8f811f902d28316d16` |
| `c12-gate-2307.json` | 66281 | `3a168f39e5fc450e9ce51b4aceff2165b75eb99726cac5cc2fdfa2ded2e2abfa` |
| `c12-gate-3307.json` | 65852 | `95963cb8459942e848f78f8e841bdb537887932e04f22c4afddfc865ab0ca948` |
| `real-ext-c12.json` | 24457 | `348abbfbbe0c1054d75d59685c8792639708abe603034dde230138841701acae` |

# P2-C14：流式干净检测驱动的自适应 NS 谱底（snr-adaptive-ns-floor，2026-12-20，远端 aiot22）

> 结论先行：把 C11 的“噪声底 + 谱展宽”判据做成流式（衰减 1 dB 帧电平直方图估计 p10/p90），在 `ap_ns.c` 里逐帧抬高/回收 NS 谱底，不改 VAD 阈值/状态机：
> - **C14c（叠加 C12 VAD 门控 AGC + 干净时冻结 AGC 提升 + 谱底上限 0.95）**：真实干净语音 PESQ **2.718 → 4.268**、STOI **0.923 → 0.987**；真实 10 dB 噪声 STOI **0.540 → 0.579**（C12 收益）；整体 PESQ **1.858 → 2.586**、STOI **0.745 → 0.807**、DNSMOS OVR **2.253 → 2.593**。
> - 合成三 seed 回归门违规 **4/5/4 → 3/4/3**（与 C12 相同，无新增违规），`p10 SI-SDR` **−19.79/−19.94/−19.64 → −14.88/−15.04/−14.85**；剩余违规为 `median SI-SDR`（NS 在纯音语料上的时变增益，基线已有）、`p10 SI-SDR` 与 VAD。
> - 仍不采用为默认：VAD 指标略退（1307 FPR 0.469→0.639、2307 minF1 0.646→0.643），且合成门未过；但它是目前唯一同时改善真实干净域与合成回归指标的 C 级候选，作为 **C15 噪声通路替换的干净侧门控基础**。

- 前置：[P2_C11](P2_C11_REAL_CALIBRATED_BYPASS_20261218.zh-CN.md)、[P2_C12](P2_C12_VAD_GATED_AGC_20261218.zh-CN.md)、[EXTERNAL_COMPARISON_REAL_SPEECH](EXTERNAL_COMPARISON_REAL_SPEECH_20261220.zh-CN.md)
- 证据：`docs/research/baselines/20261220-real/c14*-gate-*.json`、`real-ext-c14*.json`、`c14c-snr-adaptive-floor.patch`

## 1. 迭代过程（同一候选身份内的三次修正）

| 版本 | 判据 | 结果 |
|---|---|---|
| v1 | 用 noise tracker 的 `noise_sum` 算帧 SNR | 无效：tracker 噪声估计≈信号功率，SNR 恒在 0 dB 附近，指标与基线逐位相同 |
| v2 | 最小统计电平跟踪器（泄漏最小值）算 SNR | 真实干净 PESQ 2.72→2.87，仍不足；泄漏上升速率使连续语音 SNR 被压回 |
| v3 | 流式直方图估计 p90−p10 ≥ 18 dB 触发 | 真实干净 3.816/0.956，但合成门 p10 纯噪抑制 −3.6（误触发噪声段） |
| v4（C14） | v3 + `p10 ≤ −42 dBFS` + `far_end_active==0 && double_talk_active==0` | 真实干净 3.816/0.956；合成违规 4/5/4（与基线同数，但纯噪抑制变差） |
| C14b | C14 + C12（VAD 门控 AGC 提升） | 合成 3/4/3；真实干净 3.863/0.975、噪声 STOI 0.579 |
| **C14c** | C14b + 谱底上限 0.95 + 干净时冻结 AGC 增益提升 | 合成 3/4/3；真实干净 **4.268/0.987**、整体 **2.586/0.807/OVR 2.593** |

## 2. C14 实现要点

- `ap_ns_state_t` 新增 `level_hist[96]`（1 dB 步长，−90..−5 dBFS）、`level_p10_dbfs`、`level_spread_db`、`floor_adapt`。
- 每帧对输入帧计算 RMS dBFS，直方图按 0.995/帧衰减（时间常数约 2 s），求 p10/p90；`clean_capture = (spread ≥ 18 dB && p10 ≤ −42 dBFS && far_end_active == 0 && double_talk_active == 0)`。
- 自适应谱底 `target = clean ? 0.95 : floor_gain`，攻击 0.08/帧、释放 0.03/帧，再 clamp 到 `[floor_gain, 0.95]` 作为每 bin 增益下限（替代原固定 `floor_gain`）。
- `ap_ns_result_t` 新增 `clean_capture`；pipeline 在干净时禁止 AGC 增益提升（`clean_allows_increase`），避免干净采集被 AGC 抬到 target。
- 无新增开关、无 API 变更；改动全部在 `src/enhance/ap_ns.c`、`src/enhance/ap_enhance.h`、`src/core/ap_pipeline.c`（patch 已入仓，源码已回退）。

## 3. 真实语音（20 例，OSR）

| 处理器 | 整体 PESQ | 整体 STOI | DNSMOS OVR | 干净 PESQ / STOI | 噪声 PESQ / STOI |
|---|---:|---:|---:|---:|---:|
| 基线 | 1.8578 | 0.7452 | 2.253 | 2.718 / 0.923 | 1.149 / 0.540 |
| C14（仅自适应谱底） | 2.3781 | 0.7608 | 2.378 | 3.816 / 0.956 | 1.154 / 0.541 |
| C14b（+C12） | 2.4554 | 0.8037 | 2.587 | 3.863 / 0.975 | 1.154 / 0.579 |
| **C14c** | **2.5863** | **0.8069** | **2.593** | **4.268 / 0.987** | 1.154 / 0.579 |
| 输入参考 | 2.9034 | 0.8306 | 2.633 | 4.644 / 1.000 | 1.130 / 0.598 |
| C11（整条旁路，参考） | 1.9833 | 0.7578 | 2.466 | 4.644 / 1.000 | 1.149 / 0.540 |

C14c 的干净 PESQ 4.268 已接近 C11 的 4.644（差 0.38），且不需要整条旁路与延迟切换；噪声域 PESQ 仍无改善（1.154 vs 输入 1.130），这是 NS 本身的代际问题，见外部对照。

## 4. 合成三 seed 回归门（policy `validation-baseline-draft-v1`）

| seed | 基线违规 | C14 | C14b | C14c | C14c 剩余违规 |
|---|---:|---:|---:|---:|---|
| 1307 | 4 | 4 | 3 | **3** | median SI-SDR −3.31、p10 SI-SDR −14.88、VAD FPR 0.639 |
| 2307 | 5 | 5 | 4 | **4** | median −3.49、p10 SI-SDR −15.04、VAD F1 0.643 / FPR 0.431 |
| 3307 | 4 | 4 | 3 | **3** | median −3.64、p10 SI-SDR −14.85、VAD FPR 0.438 |

关键读数：

1. 违规计数与 C12 相同（3/4/3），但 `p10 SI-SDR` 从 C12 的 −18.4/−18.8/−18.6 进一步改善到 −14.9/−15.0/−14.9，说明干净段保护有效。
2. `median SI-SDR` 与基线逐位相同（−3.31/−3.49/−3.64）：合成语料 27 例中噪声段占多数，NS 对纯音+噪声的时变谱增益本身就使 SI-SDR 为负，这一项需要 NS 结构替换或修改判据口径，C14 不动它。
3. VAD 未改善且 1307 FPR 变差（0.469→0.639）：干净时谱底抬高使 NS 输出的 `speech_probability` 分布变化，VAD 观测随之变化；这是后续 VAD 重建（真实标注 + 新身份）要一起处理的耦合。

## 5. 解读与下一步

1. C14 系列证明：**把 C11 的判据流式化并落到 NS 谱底，可以在不旁路、不切延迟的前提下拿到真实干净域的大部分收益**；同时再次确认 C12 的 VAD 门控 AGC 是噪声段 STOI/BAK 改善的来源。
2. 干净侧已经接近上限（4.27 vs 4.64），下一步的边际收益在噪声侧：按 [EXTERNAL_COMPARISON_REAL_SPEECH](EXTERNAL_COMPARISON_REAL_SPEECH_20261220.zh-CN.md)，噪声域需要 SpeexDSP 级（PESQ 1.386/STOI 0.608/OVR 2.564）或 DFN 级（1.713/0.665/2.960）的 NS 替换；C14c 的 `clean_capture` 可直接作为混合门控的干净侧判据（新候选 C15）。
3. VAD 需在真实参考标注上重建（新身份，不复用 I010 权威），并与 NS 谱底变化联合验收。

## 6. 证据绑定

| 文件 | 字节 | sha256 |
|---|---:|---|
| `c14-gate-1307.json` | 66082 | `3a47dd61351d1cfa13502f4de38e10d51905a2024faf66e569ca35d69d97d8af` |
| `c14-gate-2307.json` | 66040 | `e6e9939a64a48defb575c694f40c29258bdb9291f36548161d8c5533035036ef` |
| `c14-gate-3307.json` | 66373 | `15ed3254d4095620741d15505d00079cc24b48e75e5e9688dd61eca57bd2425d` |
| `c14b-gate-1307.json` | 66087 | `dab21a5399ca672780ae29eac8e28709c5ec1750c8f5d2f03e4e8066892c092f` |
| `c14b-gate-2307.json` | 66251 | `ed8c6c487c84f654b0b3d541edebb724449d430bc03ab9a66204447eb5db0ec4` |
| `c14b-gate-3307.json` | 66151 | `4c7f0b287b81e4b147f13484c80aba1690db52293021a3683014163f9cc7c798` |
| `c14c-gate-1307.json` | 66052 | `56da3ff35dbc9d60344d53388f7832fd292cefe3ead83eff6785852da9f0146b` |
| `c14c-gate-2307.json` | 66263 | `904af0bf1db69a6d2dfe45c4bef4c17cfaf4d9449da899eea69586bfa634cfb0` |
| `c14c-gate-3307.json` | 66125 | `0661dfa5b2e11a52506c5a8e44c657f403d38287c66ea65fa7d502a19231859d` |
| `real-ext-c14.json` | 24471 | `ae3f000ea10f95f6834304d029efc7d18d3ca4d0fb1c53656b54fb3737b00ef1` |
| `real-ext-c14b.json` | 24463 | `3dde8a5cf6cab04751f340b76c82b71834359c4035ccbf47e87ae411fd0a3458` |
| `real-ext-c14c.json` | 24459 | `dbc70fe846db5d20689c3e2b372d1f004d75bd422b0afed89bf5fd6960906767` |
| `c14c-snr-adaptive-floor.patch` | 7667 | `ad975850ddded89fa695457e2074fd01ae55ba6b966d6f7cc5116a4b0a837106` |
| `apply_c14.py.txt` | 4376 | `f4e66c8a0fb0466b5cf2a23a29fa3007c6aeffcd29a32c716abb1af3147cce05` |
| `apply_c14c.py.txt` | 3944 | `555e0b0906f304508ee7cd0fc1d466924394054c009c4980850fea27b7ade5a7` |

二进制：`build-c14/ap_process_pcm`（C14）sha256 `4676b86b88192005ac0415f6366cb78cdabf9e001980645e3bf919e35c09a096`；`build-c14b/ap_process_pcm`（C14c）sha256 `f6923e8875f771ee6b37b610e5bf61f8dca89977ec3cac89b926b9a4335802f9`。

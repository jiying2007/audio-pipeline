# 外部对照（真实语音域）：基线 / C11 / C12 / RNNoise / SpeexDSP / DeepFilterNet（2026-12-20，远端 aiot22）

> 结论先行：在 20 例真实语音（10 干净 + 10 混 10 dB 噪声，OSR 8 kHz 源上采样到 16 kHz）上，重新校正三个外部包装器的声明延迟后（对齐样本：RNNoise 319、Speex 160、DFN 480）：
> 1. **干净真实语音**：基线 PESQ 2.718 / STOI 0.923 → C11 **4.644 / 1.000**（= 输入）；RNNoise **4.584 / 0.9997**、Speex 3.888 / 0.977；DFN **2.095 / 0.826**（神经 NS 对干净语音损伤最大）。
> 2. **10 dB 噪声真实语音**：基线 PESQ 1.149 / STOI 0.540 / DNSMOS OVR 1.974；DFN **1.713 / 0.665 / 2.960**（BAK 4.113，噪抑最强）；Speex **1.386 / 0.608 / 2.564**；RNNoise 1.159 / 0.597 / 2.344；C12 1.152 / 0.577 / 2.254。
> 3. **综合中位**：Speex OVR **2.859** 最高（干净 3.038、噪声 2.564），RNNoise PESQ **2.876** 最接近输入 2.903（近乎透明），DFN OVR 3.044 但干净语音拖累 PESQ 中位 1.823。
> 4. 结论：**透明通路（C11）负责干净域，噪声域必须换 NS**；轻量候选是 SpeexDSP 级算法（或 RNNoise 级），上界参考是 DFN（干净域需门控）。

- 前置：[REAL_SPEECH_SMOKE](REAL_SPEECH_SMOKE_20261218.zh-CN.md)、[P2_C11](P2_C11_REAL_CALIBRATED_BYPASS_20261218.zh-CN.md)、[P2_C12](P2_C12_VAD_GATED_AGC_20261218.zh-CN.md)
- 证据目录：`docs/research/baselines/20261220-real/`
- 局限：OSR 为 8 kHz 窄带源，4 kHz 以上无内容，PESQ-WB 绝对分受带宽上限约束，仅作相对比较；20 例小样本；三个外部包装器均为 capture-only（无 AEC、无 render），参数为默认/最小配置；RNNoise/DFN 为神经网络模型，体积/算力未做嵌入式评估。

## 1. 对照对象

| 处理器 | 版本/配置 | 声明延迟 | 实测对齐样本 |
|---|---|---:|---:|
| `build-p1/ap_process_pcm`（基线，default） | 仓库 HEAD 构建 | 10 ms | 159–160 |
| C11 `clean_bypass_proc_v6.py` | 透明通路包装器 | 0（bypass 时）/ 10 ms | 0 / 160 |
| C12 `build-c12/ap_process_pcm` | VAD 门控 AGC 提升 | 10 ms | 159–160 |
| RNNoise `rnnoise_proc_v2` | 48 kHz 3× 上采样 + RNNoise 默认模型 | 20 ms | 319 |
| SpeexDSP `speex_proc` | `speex_preprocess` 默认配置 | 10 ms | 160 |
| DeepFilterNet `dfn_proc.py` | 0.5.6 默认模型 | 30 ms | 480 |

延迟修正记录：此前 `real-ext-rnnoise.json` 使用旧包装器（声明 31 ms，实测对齐 319 样本）；`speex_proc` 源码声明 10 ms 但二进制未重编译（声明 0）；`dfn_proc.py` 由 33 改为 30 ms。本轮已重编译/重跑，下表均为校正后结果。

## 2. 总体结果（20 例）

| 处理器 | PESQ 中位 | STOI 中位 | DNSMOS OVR | DNSMOS BAK | DNSMOS SIG |
|---|---:|---:|---:|---:|---:|
| 输入（`*_in`） | 2.9034 | 0.8306 | 2.633 | 3.004 | 3.469 |
| 基线 | 1.8578 | 0.7452 | 2.253 | 2.542 | 3.290 |
| C11 | 1.9833 | 0.7578 | 2.466 | 2.608 | 3.383 |
| C12 | 1.8552 | 0.7870 | 2.484 | 2.959 | 3.333 |
| RNNoise | **2.8760** | **0.8300** | 2.642 | 3.040 | 3.491 |
| SpeexDSP | 2.6254 | 0.8161 | **2.859** | **3.485** | 3.426 |
| DeepFilterNet | 1.8231 | 0.7453 | 3.044 | **4.113** | 3.305 |

## 3. 按场景（中位）

### 3.1 干净真实语音（`real-speech-clean` ×10）

| 处理器 | PESQ | STOI | OVR | BAK |
|---|---:|---:|---:|---:|
| 输入 | 4.6439 | 1.0000 | 3.086 | 3.748 |
| 基线 | 2.7178 | 0.9229 | 2.814 | 3.345 |
| C11 | **4.6439** | **1.0000** | 3.006 | 3.725 |
| C12 | 2.7718 | 0.9434 | 2.990 | 3.824 |
| RNNoise | 4.5840 | 0.9997 | 3.049 | 3.704 |
| SpeexDSP | 3.8875 | 0.9768 | 3.038 | 3.946 |
| DeepFilterNet | 2.0947 | 0.8256 | 3.181 | 4.140 |

### 3.2 10 dB 噪声真实语音（`real-speech-noisy-10db` ×10）

| 处理器 | PESQ | STOI | OVR | BAK |
|---|---:|---:|---:|---:|
| 输入 | 1.1301 | 0.5976 | — | — |
| 基线 | 1.1487 | 0.5404 | 1.974 | 1.797 |
| C11 | 1.1487 | 0.5404 | 1.974 | 1.797 |
| C12 | 1.1518 | 0.5770 | 2.254 | 2.325 |
| RNNoise | 1.1592 | 0.5972 | 2.344 | 2.453 |
| SpeexDSP | 1.3857 | 0.6076 | 2.564 | 2.977 |
| DeepFilterNet | **1.7130** | **0.6650** | **2.960** | **4.113** |

## 4. 解读

1. **干净域**：C11 与 RNNoise 都能基本保持输入质量；Speex 干净 PESQ 损失约 0.76、STOI 损失 0.023；DFN 损失约 2.55 PESQ / 0.17 STOI，与合成语料上“clean 被压掉 20–50 dB”的结论一致，**DFN 不能裸用于干净段**。
2. **噪声域**：基线 NS 对真实噪声语音几乎无净收益（STOI 还低于输入）；Speex 提升 PESQ +0.24 / STOI +0.067 / OVR +0.59；DFN 提升 PESQ +0.58 / STOI +0.165 / OVR +0.99（BAK +2.32），是当前最强噪声域参考。RNNoise 只做轻量抑制（OVR +0.37），但几乎不损语音。
3. **组合上界（估算）**：C11 干净通路 + DFN 噪声通路，中位 PESQ 约 (1.713+4.644)/2 = **3.18**、STOI 约 **0.83**、OVR 约 **3.02**；若用 Speex 作噪声通路，中位 PESQ 约 **2.79**、STOI **0.80**、OVR **2.83**。这是**门控组合**的收益上界，需实测验证门控误判成本。
4. **与合成回归门的关系**：合成语料（纯音）上 DFN 21/27、7 违规；外部处理器未过合成回归门。说明合成门只适合做“防退化”，真实语音必须成为 P2 的并列验收面（先报告、后冻结阈值）。

## 5. 下一步（新候选身份）

- **C14（`snr-adaptive-ns-floor-v1`）**：用逐帧/滑窗 SNR 估计驱动 NS 谱底（干净段抬高 floor、噪声段保持/降低），目标同时拿到干净域 PESQ ≈ 4.5 与噪声域不低于 Speex 的 STOI/OVR，并在合成三 seed 门上不劣于 1/2/1 基线。
- **C15（门控混合）**：C11 干净旁路 + 噪声通路替换（先 SpeexDSP 级轻量算法做可达性验证，再评估 RNNoise/DFN 的资源预算）。
- 扩真实语料（16 kHz 源、更多说话人/噪声类型）并划独立 holdout；外部处理器补 AEC/render 对照与 CPU/RSS 测量。

## 6. 证据绑定

| 文件 | 字节 | sha256 |
|---|---:|---|
| `real-ext-base.json` | 24474 | `fb7080f97723bdb6a19b6137d9a8ffa18a4f179cbc7502528c7b63020d8d7e54` |
| `real-ext-c11.json` | 24473 | `1a7428ca76cf2b79456d6454396352f71ad3d3a2858f975825bf71076d83c475` |
| `real-ext-c12.json` | 24457 | `348abbfbbe0c1054d75d59685c8792639708abe603034dde230138841701acae` |
| `real-ext-rnnoise_v2.json` | 24477 | `d006654331e7ac201e0132856d6b4c5f52a3c379e28f506f61d02e21453c11d0` |
| `real-ext-speex.json` | 24455 | `785e19a6ce41e6c6a3bf6e1207b3892515232bfd4288c7135344d9a26b943d69` |
| `real-ext-dfn.json` | 24460 | `08e61e3c0bd1802539019d5395268852d7559be9e05482e157600f6630153efc` |
| `real-ext-table.json` | 3723 | `ccd490e4eef907af453f0fa9fbb58f3ca13908c3c867d6d2af28cbbd48627220` |
| `rnnoise_proc_v2.c.txt` | 3773 | `07a988914894c81769fc68419dedb42da54ce9d872306ed9c6745058e9c52419` |
| `speex_proc.c.txt` | 4622 | `ae37ae037580775ad30296afde4c589ff7e192923aa2498a036ed546535d917a` |
| `dfn_proc.py.txt` | 2625 | `9d0041d47a8e62b2674bc46c7ff531523554a9496f916c1bce6dbbd2891d2b8c` |
| `run_real_external.py.txt` | 710 | `fd491693b16d79e12da5daaf4d3b2b51f1e4b24b2b9e77485dfe6fe88f21fc9c` |
| `real_ext_table.py.txt` | 1528 | `f5391ae499951facba85150867c49d3a0b7d62a523e711b901e1d926ca545dea` |
| `probe_lag.py.txt` | 1847 | `60207c5c1ec2de6d3265e176c2b74afefecfa4847b6f5f784ad510bb66b58802` |
| `real_summary.py.txt` | 1101 | `6e24e0d117161ae729217b0c440a70b91a74e52448b79ba3cc0ce3cffa87a862` |

二进制：`rnnoise_proc_v2` sha256 `83c8b0ddf1267ec33031c18547ebe6b8dcb39f9f37ab9fcd40fca19a8924692d`；`speex_proc` sha256 `d344fb95efd0bc63a3f6286c37c312c327354e2787df1b0fb06001d7684c3109`；基线 `build-p1/ap_process_pcm` sha256 `a54697b053fbcfa13b5c6d1475cd5bb34ef7776f98d2df4a2a5588d3f43b17c6`。

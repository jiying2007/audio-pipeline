# P2-C8：电平安全区透明通路（2026-12-17，远端 aiot22）

> 结论先行：在 C2 基础上把触发条件从“低噪声底”改为“**输入电平已在安全区**”，三 seed 草稿门槛违规从 **4/5/4 降到 1/2/1**：p10 SI-SDR 改善、p10 纯噪抑制、median SI-SDR 改善三条门全部转为 PASS。剩余违规只剩 **VAD**（FPR 0.43~0.47 vs 0.25；2307 min_vad_f1 0.6462 vs 0.70）。仍为 Python 研究 shim，默认 OFF，不进产品。

- 前置：[P2_C1](P2_C1_CLEAN_BYPASS_20261217.zh-CN.md)、[P2_C2](P2_C2_RENDER_PATH_BYPASS_20261217.zh-CN.md)、[P2_C4](P2_C4_RESIDUAL_ATTRIBUTION_20261217.zh-CN.md)
- 脚本：`docs/research/baselines/20261217-smoke/clean_bypass_proc_v5.py.txt`（sha256 `dedbe51f90ce91b3c6ef9dc03bb122fc4d9313576adb0bbac50638eca10b277f`）
- 证据：`docs/research/baselines/20261217-smoke/c8-gate-{1307,2307,3307}.json`
- 绑定：`processor_sha256=dedbe51f...`、`source_revision=clean-bypass-c8-v5`、policy `validation-baseline-draft-v1`（远端临时区，未入库）

## 1. 触发口径（v5）

| 项 | C2 | C8（v5） |
|---|---|---|
| 远端/双讲 | 全部 trace 帧 `far_end_active==0 && double_talk_active==0` | 不变 |
| 噪声底 | mic 帧 RMS p20 ≤ −55 dBFS | 改为电平安全区：`p20 ≤ −38` 且 `−30 ≤ p50 ≤ −15` 且 `peak ≤ −6` dBFS |
| 输出 | mic PCM 原样复制（仅支持单声道语义） | 双麦输入按**左声道降混为单声道**输出，与评测器 `mic0` 同源 |
| 注入 trace | `clean_bypass_active`、`algorithmic_latency_ms=0`、p20 | 另加 `clean_bypass_p50_dbfs`、`clean_bypass_peak_dbfs` |

⚠️ 为什么必须降混：评测器的输入指标用 `mic0`（第一通道）；若双麦 mic 原样复制，输出长度是 2 倍，会被对齐器错估。

## 2. 触发面（三 seed 完全一致）

触发 7 例：`clean-capture`、`vad-nearend`、`stress-nearend-silent-render`、`stress-bf-offset-1/3/5`、`bf-offaxis`。

| 用例 | p20 | p50 | peak | 是否触发 |
|---|---:|---:|---:|---|
| `clean-capture` / `vad-nearend` / `stress-nearend-silent-render` | −180.0 | −25.1 | −11.1 | ✅ |
| `stress-bf-offset-1` | −53.3 | −25.1 | −11.1 | ✅ |
| `stress-bf-offset-3` | −47.2 | −25.0 | −11.0 | ✅ |
| `stress-bf-offset-5` | −43.7 | −25.0 | −10.9 | ✅ |
| `bf-offaxis` | −39.8 | −24.8 | −10.5 | ✅ |
| `ns-stationary` | −32.5 | −24.2 | −10.0 | ❌（p20 高 5.5 dB） |
| `stress-ns-nonstationary` | −31.9 | −24.6 | −8.9 | ❌（p20 高 6.1 dB） |
| `stress-doubletalk-quiet` | −25.4 | −23.1 | −12.3 | ❌（p20 高 12.6 dB） |

读数：噪声场景与透明场景的 p20 间隔约 6 dB（−39.8 vs −32.5）。当前 −38 阈值落在这条缝里，**没有噪声用例被误放行**；但余量只有约 1.8 dB，进入 C 实现前应改为 NS 内部噪声估计 + 迟滞，不能直接硬化这组常量。

## 3. 三 seed 草稿门槛：4/5/4 → 1/2/1

| 指标（阈值） | seed-1307 | seed-2307 | seed-3307 |
|---|---:|---:|---:|
| 违规数（C2 → C8） | 4 → **1** | 5 → **2** | 4 → **1** |
| `median_near_si_sdr_improvement_db`（≥0） | −3.3062 → **0.0** ✅ | −3.4847 → **0.0** ✅ | −3.6344 → **0.0** ✅ |
| `p10_near_si_sdr_improvement_db`（≥−6） | −19.7943 → **−3.321** ✅ | −19.9420 → **−3.508** ✅ | −19.6376 → **−3.665** ✅ |
| `p10_noise_only_attenuation_db`（≥0） | −0.7270 → **0.0** ✅ | −1.1068 → **0.0** ✅ | −1.1002 → **0.0** ✅ |
| `max_vad_false_positive_rate`（≤0.25） | 0.4692 ✗ | 0.4308 ✗ | 0.4385 ✗ |
| `min_vad_f1`（≥0.70） | 0.7880 ✅ | 0.6462 ✗ | 0.7636 ✅ |
| `median_erle_db`（≥20） | 26.2054 ✅ | 28.4467 ✅ | 29.4535 ✅ |
| `max_output_clip_fraction`（≤0.001） | 0.0 ✅ | 0.0 ✅ | 0.0 ✅ |

逐例：`stress-bf-offset-1/3/5`、`bf-offaxis` 输出 SI-SDR 与输入完全相同（30.51/24.49/20.96/16.69 dB），lag 0，纯噪抑制 0.0 dB；`clean-capture` 等 3 例输出 235.28 dB、lag 0。未触发的噪声用例（`ns-stationary` −2.85 dB、`stress-ns-nonstationary` −3.32 dB）仍是 NS/AGC 损伤，但它们已不绑定 p10（p10 阈值 −6，最坏 −3.67）。

## 4. 剩余违规 = 单一 VAD 轴

三 seed 的最坏 VAD FPR 用例完全一致：`stress-ns-nonstationary`（0.469/0.431/0.438）、`ns-stationary`（0.392/0.400/0.377）。2307 的 `min_vad_f1=0.6462` 来自 `stress-doubletalk-quiet`。

VAD 由 `src/enhance/ap_vad.c` 的硬编码策略驱动：

- 概率 = `clamp((ratio_db − 2) / 12, 0, 1)`，`ratio_db` 相对慢速 `noise_rms`；
- NS 上游概率经 `AP_VAD_UPSTREAM_BLEND=0.40` 混入，且 `AP_VAD_UPSTREAM_SPEECH_GUARD=0.55`；
- 判决阈值：NS 辅助 0.35、独立 0.45；hangover 强 8 帧 / 弱 6 帧；
- 注释明确写了“快速变化的噪声会产生高谱似然”，已有 crest 8~12 dB 快速噪声跟踪，但显然在 `ns-nonstationary` 上不够。

⇒ 下一步不是继续调透明通路，而是 **P2-C7：VAD 误报治理**，目标 `max_vad_false_positive_rate ≤ 0.25` 且 `min_vad_f1 ≥ 0.70`。

## 5. 边界与未做

- 本候选只覆盖 capture-only 与静音 render 两类路径；有远端语音/双讲路径完全走基线输出。
- 仍为 Python 包装器；C 实现、配置字段默认 OFF、迟滞/最短保持、单测、盲态 holdout、实机 CPU/P99/RSS 均未做。
- 不得据此把透明通路默认打开或触发 promotion。

## 6. 证据绑定

| 文件 | sha256（完整报告，远端临时区） |
|---|---|
| `v5-gate-1307.json` | `1497b3ffd791b3980505ed3513da2ceec5f74e75d7607bf604b70e8d058cbef8` |
| `v5-gate-2307.json` | `05ea8974f68dc2427d63b5eb3b13babe715bb1d81ca10632685150f299d69acf` |
| `v5-gate-3307.json` | `85c879a1f435f1bdcc6a7a718cd14dc34699a5332b533b8fee4ae5ab7ddf647c` |

复现：先 `cp clean_bypass_proc_v5.py.txt clean_bypass_proc_v5.py && chmod +x clean_bypass_proc_v5.py`，再：

```sh
python3 -B validation/tools/run_validation.py \
  --corpus /work/aiot03/workbuddy/tmp/corpus-1307/corpus.json \
  --policy /work/aiot03/workbuddy/tmp/validation-baseline-draft-v1.json \
  --dataset-lock validation/datasets.lock.json \
  --processor /work/aiot03/workbuddy/tmp/p1tools/clean_bypass_proc_v5.py \
  --output /work/aiot03/workbuddy/tmp/v5-gate-1307.json \
  --evidence-manifest /work/aiot03/workbuddy/tmp/v5-gate-1307-evidence.json \
  --source-revision clean-bypass-c8-v5
```

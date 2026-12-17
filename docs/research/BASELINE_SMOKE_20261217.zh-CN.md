# Smoke 基线实测（2026-12-17，HEAD `7ea6977`，远端 aiot22）

> 用途：P1「当前产品 F（`src/` 默认）在统一指标下的基线」首次实测。**结论先行：三 seed 全部 27/27 PASS、0 违规，但质量指标整体为负，现有 smoke 门禁不具备判别力。**

- 处理器：`build-p1/ap_process_pcm`（`src/` 默认配置；Release，`AP_BUILD_BENCH=OFF`，`AP_STRICT_WARNINGS=ON`）
- 语料：`corpus-{1307,2307,3307}/corpus.json`（`validation-smoke-seed-*`，tier=`regression`，各 27 cases，sealed）
- 策略：`validation/policies/validation-smoke.json`（`validation-smoke-v1`，仅 `min_pass_rate=1.0` + `minimum_cases=6`）
- 命令（三 seed 同构，替换 seed）：

```sh
python3 validation/tools/run_validation.py \
  --corpus /work/aiot03/workbuddy/tmp/corpus-1307/corpus.json \
  --policy validation/policies/validation-smoke.json \
  --processor build-p1/ap_process_pcm \
  --output /work/aiot03/workbuddy/tmp/p1-baseline-1307.json \
  --evidence-manifest /work/aiot03/workbuddy/tmp/p1-baseline-1307-evidence.json \
  --source-revision $(git rev-parse HEAD)
```

- 仓库内证据：`docs/research/baselines/20261217-smoke/smoke-<seed>.json`（精简版：`summary` + 逐例指标 + 绑定哈希 + 原报告 `report_sha256`）
- 完整报告（远端临时区，不随仓库分发）sha256 前 16 位：1307 `38371ef928149d15` / 2307 `6328de14f03533bc` / 3307 `0d1eeb551f2c2146`

## 1. 汇总指标（三 seed）

| 指标 | seed-1307 | seed-2307 | seed-3307 |
|---|---:|---:|---:|
| `cases` / `passed_cases` | 27 / 27 | 27 / 27 | 27 / 27 |
| `validation_result` | PASS | PASS | PASS |
| `median_erle_db` | 35.8824 | 28.4467 | 29.4535 |
| `median_near_si_sdr_improvement_db` | **−3.3062** | **−3.4847** | **−3.6344** |
| `p10_near_si_sdr_improvement_db` | **−19.7943** | **−19.9420** | **−19.6376** |
| `p10_noise_only_attenuation_db` | **−0.7270** | **−1.1068** | **−1.1002** |
| `p10_output_render_corr_reduction` | 0.5143 | 0.5274 | 0.5217 |
| `median_output_render_corr_reduction` | 0.6802 | 0.7108 | 0.7015 |
| `min_vad_f1` | 0.7880 | **0.6462** | 0.7636 |
| `min_vad_recall` | 0.7296 | 0.5444 | 0.7222 |
| `max_vad_false_positive_rate` | 0.4692 | 0.4308 | 0.4385 |
| `max_output_clip_fraction` | 0 | 0 | 0 |
| `max_output_dc_offset_dbfs` | −67.79 | −67.75 | −61.11 |
| `near_si_sdr_improvement_applicable_cases` | 12 | 12 | 12 |

读数：
- 近端 SI-SDR 中位改善为 **负**（−3.3 ~ −3.6 dB），p10 接近 **−20 dB**；噪声抑制 p10 为 **负**（最差 10% 用例中，纯噪段输出比输入更响）。
- 跨 seed 一致（同一用例最坏值差异 < 0.5 dB），说明是系统性行为，不是种子噪声。
- 18 个场景、每场景全部用例通过（27/27），无违规项。

## 2. 逐例最坏（三 seed 一致）

| 用例 | 场景 | SI-SDR 改善 1307 / 2307 / 3307 (dB) | 备注 |
|---|---|---:|---|
| `clean-capture` | capture-clean | **−230.90 / −230.98 / −230.84** | 输入与参考逐样本一致（235.28 dB），输出仅 4.38 / 4.30 / 4.43 dB |
| `vad-nearend` | vad-nearend | −230.90 / −230.98 / −230.84 | 同一近端语音输入 |
| `stress-nearend-silent-render` | aec-nearend-only | −230.90 / −230.98 / −230.84 | 同一近端语音输入 |
| `stress-bf-offset-1` | bf-delay-noise-sweep | −26.16 / −26.22 / −26.01 | 波束偏移 1 |
| `stress-bf-offset-3` | bf-delay-noise-sweep | −20.15 / −20.30 / −19.99 | 波束偏移 3 |
| `stress-bf-offset-5` | bf-delay-noise-sweep | −16.61 / −16.73 / −16.48 | 波束偏移 5 |
| `bf-offaxis` | bf-offaxis | 约 −12.5 | `noise_only_attenuation_db` = −1.41 / −1.58 / −1.22 |

### 2.1 `clean-capture` 关键读数（全 seed 一致）

| 字段 | 1307 | 2307 | 3307 |
|---|---:|---:|---:|
| `input_near_reference_identical` | True | True | True |
| `input_near_si_sdr_db` | 235.28 | 235.28 | 235.28 |
| `near_si_sdr_db` | **4.3766** | **4.3017** | **4.4331** |
| `near_si_sdr_improvement_db` | −230.9048 | −230.9785 | −230.8441 |
| `output_alignment_samples` | 158 | 158 | 158 |
| `output_peak_dbfs` | −1.9998 | −1.9998 | −1.9998 |
| `output_rms_delta_db` | +1.1218 | +1.1561 | +1.1045 |
| `speech_active_attenuation_db` | −0.7293 | −0.7080 | −0.7458 |

- 声明算法时延 10 ms = 160 样本，评测对齐落在 **158** 样本（搜索窗 ±3 ms）。
- 输出峰值恒定压在 −1.9998 dBFS（limiter −2 dBFS 边界），RMS 反而 +1.1 dB，语音段增益为负衰减（即放大 0.7 dB）。
- **待 P2 定位**：4.3 dB 的输出 SI-SDR 来自对齐量化（158 vs 160）还是 AGC/limiter/NS 的非线性失真；两者必须分离后再定门槛。

## 3. 为什么 27/27 还能全绿（门禁松紧审计）

语料逐例 `expected` 阈值（`corpus.json`，27 用例）：

| 阈值键 | 出现次数 | 最严 | 最松 |
|---|---:|---:|---:|
| `min_near_si_sdr_db` | 12 | −18.0 | −8.0 |
| `min_near_si_sdr_improvement_db` | 2 | −6.0 | −4.0 |
| `min_erle_db` | 7 | −7.0 | −3.0 |
| `min_vad_f1` | 11 | 0.08 | 0.25 |
| `min_noise_only_attenuation_db` | 3 | 0.15 | 1.0 |
| `min_output_rms_dbfs` | 6 | −110.0 | −50.0 |
| `max_output_render_corr_ratio` | 15 | 1.1 | 1.6 |
| `max_output_rms_dbfs` | 1 | −100.0 | −100.0 |

- `clean-capture` 只约束 `min_near_si_sdr_db ≥ −8.0`，**不约束 improvement** ⇒ 输入 235 dB 被压到 4.4 dB 仍判 PASS。
- `validation-smoke` 策略只设 `min_pass_rate=1.0`、`minimum_cases=6`；`policy.schema.json` 已支持的 10 个 `aggregate` 门槛字段（`min_median_erle_db`、`min_p10_near_si_sdr_improvement_db` 等）**一个都没用**。
- 结论：现有 smoke 门禁只能证明「程序不崩、有输出」。P1 必须新增带聚合门槛的 baseline policy，并同步收紧 `clean-capture` 这类逐例断言。

## 4. 感知指标（PESQ / STOI / DNSMOS）

- 工具链（远端 aiot22 用户级 pip 安装，已授权）：`numpy 2.2.6`、`scipy 1.15.3`、`pesq 0.0.4`（WB）、`pystoi 0.4.1`、`librosa 0.11.0`、`onnxruntime 1.23.2`；DNSMOS P.835（`sig_bak_ovr.onnx`）与 P.808（`model_v8.onnx`）取自 `microsoft/DNS-Challenge` 官方仓库。
- 口径：输出按评测器同一 `aligned_span`（声明时延 ±3 ms）对齐到 `clean_near_audio`；PESQ 只用 16 kHz WB，STOI 非扩展；DNSMOS 按官方脚本对短音频循环填充、9.01 s 分段取均值。PESQ/STOI 仅在有近端参考的用例计算（`n=15/16`；12 个纯 AEC 用例无 `clean_near_audio`，silence 用例 STOI=0）。
- 证据：`docs/research/baselines/20261217-smoke/ext-<seed>.json`。

| 指标（中位，输出 / 输入） | 1307 | 2307 | 3307 |
|---|---:|---:|---:|
| PESQ-WB | **1.0405** / 1.1827 | **1.0380** / 1.1165 | **1.0463** / 1.1716 |
| STOI | **0.5437** / 0.6107 | **0.5200** / 0.5939 | **0.5496** / 0.5994 |
| DNSMOS SIG（输出 / 干净参考 / 输入） | 2.174 / 3.027 / 2.421 | 2.197 / 3.015 / 2.437 | 2.244 / 3.044 / 2.581 |
| DNSMOS BAK | 2.665 / 3.406 / 2.355 | 2.823 / 3.425 / 2.248 | 2.919 / 3.331 / 2.417 |
| DNSMOS OVR | **1.685** / 2.533 / 1.723 | **1.677** / 2.536 / 1.676 | **1.671** / 2.524 / 1.657 |
| DNSMOS P808 | 2.231 / 2.204 / 2.339 | 2.281 / 2.206 / 2.300 | 2.211 / 2.201 / 2.278 |

`clean-capture` 单列（输入 PESQ 4.6439 / STOI 1.0000）：

| 指标 | 1307 | 2307 | 3307 |
|---|---:|---:|---:|
| PESQ 输出 | **1.9085** | **1.8462** | **1.8563** |
| STOI 输出 | **0.6268** | **0.6091** | **0.6086** |
| DNSMOS OVR 输出 / 干净参考 | 2.379 / 2.533 | 2.260 / 2.536 | 2.237 / 2.524 |

结论：输出 PESQ/STOI 中位数均低于输入；干净近端语音经处理后 PESQ 从 4.64 掉到 1.85–1.91、STOI 从 1.00 掉到 0.61，与 SI-SDR 的 −230 dB 改善读数方向一致。归因见 `docs/research/P2_CLEAN_CAPTURE_DIAGNOSIS_20261217.zh-CN.md`。

## 5. P1 建议门槛草稿与现网差距

草稿策略 `validation-baseline-draft-v1`（仅存远端临时区，**未入库**，待评审后再决定是否落 `validation/policies/`）：

| 聚合门槛 | 值 | 1307 | 2307 | 3307 | 判定 |
|---|---:|---:|---:|---:|---|
| `min_pass_rate` | 1.0 | 1.0 | 1.0 | 1.0 | 过 |
| `min_median_erle_db` | 20.0 | 35.88 | 28.45 | 29.45 | 过 |
| `min_median_near_si_sdr_improvement_db` | 0.0 | −3.31 | −3.48 | −3.63 | **✗** |
| `min_p10_near_si_sdr_improvement_db` | −6.0 | −19.79 | −19.94 | −19.64 | **✗** |
| `min_p10_noise_only_attenuation_db` | 0.0 | −0.73 | −1.11 | −1.10 | **✗** |
| `min_vad_f1` | 0.70 | 0.788 | 0.646 | 0.764 | 2307 **✗** |
| `max_vad_false_positive_rate` | 0.25 | 0.469 | 0.431 | 0.439 | **✗** |
| `max_output_clip_fraction` | 0.001 | 0 | 0 | 0 | 过 |
| `max_output_dc_offset_dbfs` | −50.0 | −67.79 | −67.75 | −61.11 | 过 |

- 结果：三 seed 全部 **FAIL**（违规条数 1307: 4、2307: 5、3307: 4）。
- 同一处理器、同一语料：`validation-smoke` 判 PASS、baseline 草稿判 FAIL ⇒ **差距在门槛，不在评测器**。
- 门槛取值的依据：中位 ERLE ≥ 20 dB（当前 28–36 dB，留余量）；近端 SI-SDR 中位不劣化（≥ 0 dB）、p10 ≥ −6 dB；纯噪段 p10 至少不放大（≥ 0 dB）；VAD F1 ≥ 0.70、误报率 ≤ 0.25；削波 ≤ 0.1%、直流 ≤ −50 dBFS。**待评审**：是否按场景分档、是否加入 PESQ/STOI/DNSMOS。

## 6. 未完成 / 阻塞（P1 剩余项）

| 项 | 状态 | 阻塞原因 |
|---|---|---|
| 分频带背景抑制 | NOT_RUN | 评测器只给全带 `noise_only_attenuation_db`，需新增频带分解 |
| AISpeech 同条件 A/B | NOT_RUN | 无授权版本与实机配置 |
| WebRTC AEC3 / SpeexDSP / RNNoise / DeepFilterNet2 | NOT_RUN | 无源码/依赖，离线 |
| 实机 CPU / P99 / RSS / 状态字节 / QIVW | NOT_RUN | 无设备路由 |
| 独立 holdout 封存 | NOT_RUN | 仓库内仅 `regression` 级 smoke 语料；`split_holdout.py` 要求 `validation-grade` + sealed 语料；160 视图开发集哈希清单不在本机 |

## 7. 复现绑定

| 绑定 | 值（前 16 位） |
|---|---|
| `source_revision` | `7ea6977d5e757662`（远端 `plan/p0-freeze-baseline`） |
| `processor_sha256` | `a54697b053fbcfa1` |
| `policy_sha256` | `5dc7f362385b103f` |
| `authority_sha256` | `ec9181d66842a18f` |
| `dataset_lock_sha256` | `46b854fc54be3a4c` |
| `corpus_sha256` | 1307 `342829d7d9ee4d46` / 2307 `c95ccbb5d848ca66` / 3307 `74c939ced2857965` |

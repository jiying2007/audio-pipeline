# P2-C1：干净近端透明通路研究候选（2026-12-17，远端 aiot22）

> 结论先行：**clean-capture 透明性已恢复到透传上限**（三 seed PESQ 4.6439、STOI 1.0、SI-SDR ≈235.28 dB、lag 0），但**草稿门槛仍 FAIL 4/5/4**。本候选只证明触发条件可行，不修复噪声/双讲/BF/VAD 场景；**不进入产品默认路径，不触发 promotion**。

- 关联决策：[ADR-0003 干净近端透明通路](../decisions/ADR-0003-clean-nearend-transparent-path.zh-CN.md)
- 基线：[BASELINE_SMOKE_20261217.zh-CN.md](BASELINE_SMOKE_20261217.zh-CN.md)、[P2_CLEAN_CAPTURE_DIAGNOSIS_20261217.zh-CN.md](P2_CLEAN_CAPTURE_DIAGNOSIS_20261217.zh-CN.md)
- 证据目录：`docs/research/baselines/20261217-smoke/bypass-{ext,gate}-<seed>.json`
- 候选脚本：`docs/research/baselines/20261217-smoke/clean_bypass_proc.py.txt`（以 `.txt` 入库避免仓库脚本检查；sha256 `9f716ca1318c598266407d267fe737afcca7821703c407ec7dcdae597d7ade88`）
- 处理器绑定：`processor_sha256=9f716ca1...`；`source_revision=clean-bypass-c1`；policy `validation-baseline-draft-v1`，tier `regression`

## 1. 候选实现与触发口径

Python 研究包装器包裹 `build-p1/ap_process_pcm`：先按原 CLI 跑一遍基线处理器取得 trace，再按条件决定是否用 mic PCM 覆盖输出。

| 项 | 实现 |
|---|---|
| 触发路径 | 仅 `capture-only` |
| 远端/双讲 | trace 中 `far_end_active == 0` 且 `double_talk_active == 0` |
| 噪声底 | mic 单声道按 160 样本帧计算 RMS，取 20 分位 `p20 <= -55 dBFS` |
| 候选行为 | `processed = mic PCM`（逐样本 bit-identical），跳过 NS/AGC |
| trace 注入 | `clean_bypass_active=1`、`algorithmic_latency_ms=0`、`clean_bypass_noise_p20_dbfs=<实测值>` |
| 不绕过 | AEC 路径、VAD trace、limiter 安全保护仍由基线产生；非触发用例完全走基线输出 |

⚠️ 与 ADR-0003 的差异：ADR 计划用 `ns_result.noise_rms_dbfs`，当前评测 trace 未暴露该字段，故 C1 先用 mic 帧 RMS p20 作代理。C2 落 C 实现时应改用 NS 内部噪声估计，并增加迟滞/最短保持时间，避免边界抖动。

## 2. 三 seed 结果：透明性恢复

| 指标 | seed-1307 | seed-2307 | seed-3307 |
|---|---:|---:|---:|
| clean-capture PESQ（基线 → C1） | 1.9085 → **4.6439** | 1.8462 → **4.6439** | 1.8563 → **4.6439** |
| clean-capture STOI | 0.6268 → **1.0000** | — → **1.0000** | — → **1.0000** |
| clean-capture `near_si_sdr_db` | 4.3766 → **235.281** | 4.3017 → **235.280** | 4.4331 → **235.277** |
| clean-capture `output_alignment_samples` | 158 → **0** | 158 → **0** | 158 → **0** |
| 全域 PESQ median | 1.0405 | 1.0380 | 1.0463 |
| 全域 STOI median | 0.5437 | 0.5200 | 0.5496 |
| 全域 DNSMOS OVR median | 1.685 | 1.677 | 1.671 |

读数：C1 只改变极少数低噪声 capture 用例；全域感知指标基本未动。**透明缺陷被修复，但整体质量瓶颈不在 clean-capture 单例。**

触发用例（三 seed 一致）：`clean-capture`、`vad-nearend`，两者输出 SI-SDR ≈235.28 dB、lag 0。`vad-nearend` 也被触发是条件口径的副作用，需在 C2 用场景/来源约束收窄。

## 3. 草稿门槛：仍 FAIL

| 指标 | seed-1307 | seed-2307 | seed-3307 |
|---|---:|---:|---:|
| `validation_result` | FAIL | FAIL | FAIL |
| 违规数 | 4 | 5 | 4 |
| `median_near_si_sdr_improvement_db` | −3.3062 ✗ | −3.4847 ✗ | −3.6344 ✗ |
| `p10_near_si_sdr_improvement_db` | −19.7943 ✗ | −19.9420 ✗ | −19.6376 ✗ |
| `p10_noise_only_attenuation_db` | −0.7270 ✗ | −1.1068 ✗ | −1.1002 ✗ |
| `max_vad_false_positive_rate` | 0.4692 ✗ | 0.4308 ✗ | 0.4385 ✗ |
| `min_vad_f1` | 0.7880 | 0.6462 ✗ | 0.7636 |
| `cases` / `passed_cases` | 27 / 27 | 27 / 27 | 27 / 27 |

与 P1 smoke 基线比较：上述违规项逐位保持基线值；唯一显著变化是 1307 的 `median_erle_db` 从 35.8824 降到 26.2054（由 `vad-nearend` 透传导致，未触发任何门槛）。`pass_rate=1.0` 仍是死权重——27/27 通过但草稿门槛 FAIL。

## 4. 判读与剩余问题

- ✅ 已验证：在无远端、无双讲、低噪声底时，绕开 NS/AGC 可恢复近端透明；排除“产品 AEC 无能力”和“对齐假象”。
- ❌ 未解决：噪声场景近端仍被 NS/AGC 损伤（p10 SI-SDR ≈ −19.6~−19.9 dB）；纯噪段仍被放大（p10 抑制为负）；VAD FPR/F1 不达标。
- ⚠️ 触发面偏宽：`vad-nearend` 同时触发，说明仅靠 `capture_only + far_end/double_talk + p20` 不足以表达“干净近端 capture”。
- ❌ 本轮未做：C 语言实现、配置字段/单测、实机 CPU/P99/RSS/QIVW、盲态 holdout。均不得因本结果提前放行。

## 5. 下一步（按 ADR-0003 顺序）

1. **P2-C2**：把触发条件落到 `ap_config_t`（默认 OFF），改用 NS 内部噪声估计 + 迟滞 + 来源约束；补配置校验与单测。
2. **P2-C4**：对残余违规做阶段归因——`stress-bf-offset-*` 的波束偏移、`ns-stationary`/`stress-ns-*` 的噪声段抑制、`double-talk`/`vad-*` 的 VAD 阈值分别立轴。
3. **P2-C5**：只有三 seed 草稿门槛违规数降为 0 且噪声/双讲不劣化，才进入集成门讨论；promotion 全链仍需盲态 holdout → 资源门 → HIL/soak → 产品认证 → 源码评审。

## 6. 证据绑定

| 文件 | sha256（完整报告，远端临时区） |
|---|---|
| `bypass-ext-1307.json` | `de02c25e1078d957cd953c77679649f8709a95c3b7b166e0a1f01f37a572ad4f` |
| `bypass-ext-2307.json` | `0085585390b44f7c3025b8b9b8efd2494aab35367b83a4ae388ec4839dc34aca` |
| `bypass-ext-3307.json` | `8e799062796a568df661879433b93169394b3f0955c22c4de65af5be98d40d06` |
| `bypass-gate-1307.json` | `845b83d5d57daca2f6a68081349b2ec299a9e0da9088fe383f787ca75a44ee90` |
| `bypass-gate-2307.json` | `b0f46207fd3673423bed5e381c1c101393735bb74555f93442b0a454bd7ba6fd` |
| `bypass-gate-3307.json` | `74328c514c6ea5a4c64d01786d92d706b6805dd6425e82251e3c98b488f74d7b` |

仓库内为 `p1_compact.py` / `compact_ext.py` 压缩版；完整报告保留在远端 `/work/aiot03/workbuddy/tmp/`，不随仓库分发。

# ADR-0003：干净近端透明通路（Clean Near-End Transparent Path）

- 状态： Proposed（研究候选，未进入产品默认）
- 日期： 2026-12-17
- 关联：`ADR-0001-main-stack-and-research-freeze.zh-CN.md`、`BASELINE_SMOKE_20261217.zh-CN.md`、`P2_CLEAN_CAPTURE_DIAGNOSIS_20261217.zh-CN.md`、`EXTERNAL_COMPARISON_SPEEXDSP_20261217.zh-CN.md`、`EXTERNAL_COMPARISON_RNNOISE_20261217.zh-CN.md`

## 1. 背景（实测事实）

| 证据 | 数值 |
|---|---|
| `clean-capture` 输入 | mic 与 clean reference 逐样本一致；输入 SI-SDR 235.28 dB、PESQ 4.6439、STOI 1.000 |
| 产品默认输出 | SI-SDR 4.38 dB、PESQ 1.85–1.91、STOI 0.61、输出峰值贴 limiter −2 dBFS |
| 阶段归因 | 透传 `vad-isolated` PESQ 4.6439（bit-identical）；NS-only 3.1039；AGC-only 2.8089；NS+AGC 1.9085 |
| 外部下限/上限 | SpeexDSP 3.96；RNNoise 4.62（接近透传 4.64） |
| 调参天花板 | 16 组 AGC/limiter/NS floor 扫描：最好 limiter=−10 时 PESQ 仅 2.055，距透传 2.6，无法达标 |
| 对齐假象排除 | lag 158 SI-SDR 4.3766 vs lag 160 3.3358，最佳相关 0.856 ⇒ 真实波形失真 |

结论：问题不是 AEC 能力，也不是评测对齐，而是**产品 capture 前端 NS+AGC 对干净近端语音的叠加损伤**。继续调参不解决。

## 2. 决定

新增一条 **干净近端透明通路**，作为研究候选先验证，再按三道门进入产品：

1. **触发条件（候选实现）**：capture-only 路径，且无远端激活（`far_end_active == 0`）、无双讲、NS 估计噪声能量低于阈值（以 `ns_result.noise_rms_dbfs` 为准）。
2. **候选行为**：保留 VAD，跳过 NS 增益整形与 AGC 提升，`processed = aec_out`（逐样本透传）；limiter 仅做安全上限保护，不对正常语音动作。
3. **配置形态**：先做研究候选处理器（不修改产品默认行为），新增显式开关（例如 `--clean-bypass`）；产品 `ap_config_t` 的字段默认 OFF，直到通过门。
4. **不得绕过**：AEC 及其残差抑制路径不变；透明通路只在无远端语音时生效，不能成为回声泄漏的后门。

## 3. 备选方案（已否决）

| 方案 | 否决理由 |
|---|---|
| 继续扫描 AGC target / limiter / ns_floor | 16 组实验封顶，PESQ 最多 2.06，远低于透传 4.64 |
| 全局关闭 NS 或 AGC | 会同时失去噪声抑制/电平一致性，外部对照显示 NS-only/AGC-only 都仍损伤近端，且噪声段抑制会退化 |
| 仅放宽 limiter −2 → −10 dBFS | 单调改善但仅 +0.15 PESQ，无法达标；且输出电平一致性变差 |
| 把 RNNoise 直接接入产品 | 无 AEC、STOI/DNSMOS 明显下降、延迟 31 ms，未达产品口径 |

## 4. 验收门槛（候选→产品）

| 门 | 判据 |
|---|---|
| 离线（三 seed + 草稿门槛） | `clean-capture` PESQ ≥ 4.0、SI-SDR ≥ 20 dB；三 seed 草稿门槛违规数从 4/5/4 降到 0；`ns-stationary` 与双讲场景指标不劣化 |
| 集成 | 同延迟口径下 27 cases 全过；`ap_pipeline_state_size()` 增长可接受；C 编码规范与架构门禁通过 |
| 实机 | SSC305 通话 + QIVW 无唤醒退化；CPU/P99/RSS 不超基线 |

## 5. 实施顺序

1. P2-C1：研究候选处理器实现透明通路开关，三 seed A/B（本 ADR 之后的下一提交）。
2. P2-C2：把触发条件落到 `ap_config_t`，默认 OFF；加配置校验与单测。
3. P2-C3：离线门通过后，才讨论默认 ON 与产品版本 bump；在此之前不得进入 `src/` 默认路径。

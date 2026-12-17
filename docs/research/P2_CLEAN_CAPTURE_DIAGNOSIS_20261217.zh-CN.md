# P2 定位：clean-capture 近端失真归因（2026-12-17）

> 基于 P1 的三 seed 基线。`clean-capture` 用例中 mic 与 `clean_near_audio` **逐样本一致**（输入 SI-SDR 235.28 dB），但产品默认链输出 SI-SDR 仅 4.30–4.43 dB（“改善” −230.9 dB）、PESQ 从 4.6439 掉到 1.85–1.91。本文回答两件事：这是对齐假象还是真实失真？哪个阶段造成的？

## 1. 方法与口径

- 处理器：`build-p1/ap_process_pcm`（P0 后构建，源版本 `7ea6977`；`src/` 默认配置）。
- 用例：`corpus-1307/cases/clean-capture`，16 kHz / 单声道 / 64,000 样本。
- 阶段隔离：`examples/process_pcm.c` 的 `--capture-profile`：`vad-isolated` = VAD only（透传）、`agc-isolated` = AGC、`ns-isolated` = NS+VAD、`default` = NS+VAD+AGC（capture-only 时关闭 SYNC/AEC/RES）。
- 指标：SI-SDR/STOI 用评测器同一 `aligned_span`（声明 10 ms 时延 ±3 ms 搜索）；PESQ-WB 自带对齐，用作跨 profile 的稳健比较；输出峰值 dBFS 直接统计。

## 2. 阶段归因表

| profile | 阶段 | 评测器 lag | SI-SDR (dB) | PESQ-WB | STOI | 输出峰值 |
|---|---|---:|---:|---:|---:|---:|
| `vad-isolated` | VAD only（**逐样本透传**） | 139 | 1.57* | **4.6439** | 0.7963* | −11.07 |
| `agc-isolated` | AGC | 139 | −0.27* | 2.8089 | 0.5869* | **−1.9998** |
| `ns-isolated` | NS + VAD | 160 | 8.7889 | 3.1039 | 0.7658 | −11.74 |
| `default` | NS + VAD + AGC | 158 | 4.3766 | **1.9085** | 0.6268 | **−1.9998** |

- 已逐样本验证：`vad-isolated` 输出与 mic 输入 **bit-identical**（64,000/64,000 样本相同）。因此 PESQ 4.6439 = 输入 PESQ，是透传基线。
- `*` 透传与 AGC-only 路径实际没有 10 ms 音频延迟，评测器按“声明延迟 10 ms”搜索，落在 lag=139 的伪对齐上；这两个 profile 的 SI-SDR/STOI 被错位污染，**不能**按字面与 default 比较。PESQ 自带对齐，不受此影响。

## 3. 结论

1. **−230.9 dB 不是对齐假象，是真实波形失真。** 对 default 输出做 lag 150–170 逐样本扫描：最佳 lag=158 时 SI-SDR=4.3766、相关系数 0.856；lag=160（声明值）时 SI-SDR=3.3358。对齐量化最多解释约 1 dB，最佳相关也只有 0.856。
2. **NS 与 AGC 各自都损伤干净近端语音，叠加后更差。** 透传 PESQ 4.6439 → NS-only 3.1039 → AGC-only 2.8089 → default 1.9085。AGC 把输出峰值推到 limiter 的 −1.9998 dBFS，同时 PESQ 掉 1.8；NS 即使单独工作也掉 1.5。
3. **评测器的固定延迟假设只对含 NS 路径成立。** NS-only lag=160、default lag=158，而透传/AGC-only 的真实延迟接近 0（被搜索窗约束到 139）。这会让“profile 隔离实验”的 SI-SDR/STOI 读数系统性偏低。P2 必须让 expected delay 随 profile/阶段变化，或把 PESQ 作为跨 profile 主指标。

## 4. 下一步实验队列（P2）

| 编号 | 实验 | 判据 |
|---|---|---|
| E1 | AGC target/limiter 阈值扫描（当前 CALL 默认 −20 / −2 dBFS） | clean-capture PESQ ≥ 4.0、输出峰值不再贴 limiter |
| E2 | `ns_floor` 扫描（当前 CALL 0.12 / ASSISTANT 0.18） | clean-capture PESQ ≥ 4.0 且噪声段抑制不劣化 |
| E3 | ~~profile-aware expected delay（或 PESQ 主指标）落到评测器~~ **已实现（见下）** | 透传 profile 的 SI-SDR 回到 > 100 dB |

### E3 修复（本轮提交）

- `validation/tools/run_validation_engine.py` 新增 `expected_output_delay_samples()`：`default` / `ns-isolated` 仍按声明的 10 ms 锚定；`vad-isolated` / `agc-isolated` / `bf-isolated` 这类不缓冲音频的透传 profile 按 **0** 锚定。
- 同一函数同时用于 `output_alignment_samples` 与噪声/语音段衰减的 `output_delay`，避免透传路径被伪对齐污染。
- 新增 `tests/test_validation_profile_delay.py`（4 个 unittest）：透传 profile 的逐样本透传输出 SI-SDR > 100 dB 且 lag=0；DSP profile 仍按声明时延锚定。
- 影响范围：只改变隔离 profile 的归因读数；产品默认与三 seed smoke 基线的指标不变（仍是 `default` profile）。
- 真机验证（aiot22，同一 `clean-capture` + `build-p1/ap_process_pcm`）：`vad-isolated` 输出逐样本透传，修复前 lag=139 / SI-SDR 1.57 / STOI 0.796，修复后 **lag=0 / SI-SDR 235.28 / STOI 1.000**；`agc-isolated` 从 −0.27 / 0.587 修正为 7.96 / 0.641。`ns-isolated` 与 `default` 不变（8.79 / 4.38）。
- 远端验证：`python3 -m unittest tests.test_validation_profile_delay` 4 tests OK；`run_validation.py --self-test` 三项 OK；`docs_consistency.py` PASS。
| E4 | 三 seed 回归 + 草稿门槛复测 | 草稿门槛违规数从 4/5/4 降到 0 |

## 5. E1/E2 调参实验（2026-12-17，远端 sweep）

- 方法：直接用 `ap_process_pcm --agc-target-dbfs / --limiter-dbfs / --ns-floor` 在 `clean-capture` 与 `ns-stationary` 上跑 16 组（seed 1307）；PESQ/SI-SDR 口径同上。证据：`docs/research/baselines/20261217-smoke/p2-sweep-1307.json`。
- 结果（节选）：

| `agc_target` | `limiter` | `ns_floor` | clean PESQ | clean SI-SDR (dB) | clean 峰值 | ns-stationary 近端 SI-SDR 改善 |
|---:|---:|---:|---:|---:|---:|---:|
| −20 | −2 | 0.12 | 1.9085 | 4.3766 | −2.00 | +2.51 |
| −20 | −6 | 0.12 | 1.9989 | 5.2293 | −6.00 | +2.90 |
| −20 | −10 | 0.12 | **2.0550** | **6.1706** | −10.00 | **+3.29** |
| −24 | −10 | 0.12 | 1.9639 | 4.8588 | −10.00 | +2.34 |
| −28 | −6 | 0.12 | 1.5346 | 0.9464 | −6.00 | +1.08 |
| −28 | −6 | 0.18 | 1.8983 | 0.9271 | −6.00 | +1.21 |
| −28 | −6 | 0.02 | 1.3235 | 0.6698 | −6.00 | +0.82 |
| −28 | −6 | 0.00 | 处理器拒绝（无效配置） | — | — | — |

- **E1/E2 不达标**：
  - 唯一单调改善方向是放宽 limiter（−2 → −10 dBFS）：clean PESQ 1.91 → 2.06、SI-SDR 4.38 → 6.17，但距透传基线 4.64 仍差约 2.6，未达判据 ≥ 4.0。
  - 降低 AGC target（−20 → −28）让 clean 与 NS 两端同时变差；`ns_floor` 在 0.02–0.18 区间影响不到 0.6 PESQ，无法修复。
  - 结论：**继续调参解决不了干净近端被损伤的问题，必须改算法/路径**（例如 clean near-end 检测后旁路 AGC/NS，或提供近端透明通路）。这正对应方案的 P2「算法代际」，而不是在 P1 门槛上继续调数字。

> 复现脚本（远端 aiot22 临时区，未入库）：`/work/aiot03/workbuddy/tmp/p1tools/{diag_clean,diag_profile,diag_stages,check_vad,tune_sweep}.py`；基线证据见 `BASELINE_SMOKE_20261217.zh-CN.md` 第 4 节。

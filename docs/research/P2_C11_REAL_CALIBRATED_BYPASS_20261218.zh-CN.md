# P2-C11：按真实语音标定的透明通路候选（clean-bypass-v6，2026-12-18，远端 aiot22）

> 结论先行：C8 的电平分位窗口在真实语音上 0/20 触发（见 [REAL_SPEECH_SMOKE](REAL_SPEECH_SMOKE_20261218.zh-CN.md)）。C11 把判据换成“噪声底 + 估计 SNR”：`p10 ≤ −42 dBFS 且 (p90 − p10) ≥ 18 dB 且 peak ≤ −1 dBFS 且无远端/双讲激活`。结果：
> - **真实干净语音 9/10 触发**（第 10 条 `real-clean-09` 估计 SNR 17.77 dB，差 0.23 dB 未触发），干净集 PESQ 中位从 2.720 恢复至 **4.644**、STOI 0.923→**1.000**；
> - **真实 10 dB 噪声 0/10 触发**，不改变 NS 路径；
> - **合成三 seed 回归门保持 1/2/1 条违规，全部仍为 VAD**；非 VAD 指标进一步改善：`p10_near_si_sdr_improvement_db` −19.8/−19.9/−19.6 → **−5.15/−4.68/−4.34**，`median` −3.3/−3.5/−3.6 → **0.0/0.0/0.0**。

- 前置：[REAL_SPEECH_SMOKE](REAL_SPEECH_SMOKE_20261218.zh-CN.md)、[P2_C8](P2_C8_LEVEL_SAFE_BYPASS_20261217.zh-CN.md)
- 证据：`docs/research/baselines/20261218-real/c11-gate-*.json`、`real-ext-c11.json`、`real-c11-bypass.json`

## 1. 判据

对输入 mic（双麦取左声道，20 ms 帧 / 10 ms 步长）计算逐帧 RMS dBFS：

- `p10`：噪声底估计（真实干净语音 −43~−48 dBFS；10 dB 噪声 −35~−38 dBFS）；
- `p90`：语音活动电平；`snr_est = p90 − p10`；
- `peak`：整条峰值。

触发条件：`not far_or_doubletalk_active && p10 <= -42.0 && snr_est >= 18.0 && peak <= -1.0`。
触发时输出原始 mic（双麦取左声道，单麦直拷），`algorithmic_latency_ms = 0`，trace 记录 `clean_bypass_active/p10/p90/snr_est/peak`。

阈值标定依据（`criterion_stats.py.txt`）：

| 集合 | p10 (dBFS) | snr_est (dB) |
|---|---|---|
| 真实干净 ×10 | −48.0 ~ −43.2 | 17.77 ~ 27.9 |
| 真实 10 dB 噪声 ×10 | −38.4 ~ −35.3 | 13.7 ~ 16.0 |
| 合成 `stress-ns-quiet-speech`（3307） | −43.7 | 17.1 |
| 合成 `stress-bf-offset-5` | −44.5 | 25.5 |

注意：`snr_min=17.0` 时真实干净 10/10 触发，但合成 3307 `stress-ns-quiet-speech` 也会被误判为干净（`min_noise_only_attenuation_db` 0.0 < 0.15，违规升为 3），因此定为 18.0。阈值边界与真实干净最小余量仅 0.23 dB，**必须用更大真实语料重新标定**，不能当作最终值。

## 2. 真实语音结果（20 例）

| 指标 | 基线 median | C8 median | C11 median | 输入 median |
|---|---:|---:|---:|---:|
| PESQ-WB | 1.8578 | 1.8578 | **1.9833** | 2.9034 |
| STOI | 0.7452 | 0.7452 | **0.7578** | 0.8306 |
| DNSMOS OVR | 2.253 | 2.253 | **2.466** | 2.633 |

按场景：

| 场景 | 基线 PESQ / STOI | C11 PESQ / STOI | bypass 触发 |
|---|---:|---:|---:|
| `real-speech-clean` | 2.720 / 0.923 | **4.644 / 1.000** | **9 / 10** |
| `real-speech-noisy-10db` | 1.154 / 0.541 | 1.154 / 0.541 | 0 / 10 |

`real-clean-09` 未触发，仍走基线（PESQ 2.7 左右）；其余 9 条与输入逐位一致。

## 3. 合成回归门（policy `validation-baseline-draft-v1`）

| seed | 违规数（C8 → C11） | 剩余违规 | p10 SI-SDR 改善 | median SI-SDR 改善 |
|---|---:|---|---:|---:|
| 1307 | 1 → 1 | `max_vad_false_positive_rate` 0.4692 | −19.79 → **−5.15** | −3.31 → **0.00** |
| 2307 | 2 → 2 | `min_vad_f1` 0.6462、`max_vad_false_positive_rate` 0.4308 | −19.94 → **−4.68** | −3.48 → **0.00** |
| 3307 | 1 → 1 | `max_vad_false_positive_rate` 0.4385 | −19.64 → **−4.34** | −3.63 → **0.00** |

`min_vad_f1` / `max_vad_false_positive_rate` 与基线逐位相同：C11 保留基线 VAD trace（与 C8 同语义），VAD 仍是唯一未过门项。

## 4. 解读与边界

1. C11 证明“透明通路 + 噪声底/SNR 判据”可以同时满足真实干净语音透明性与合成回归门；C8 的失败是判据问题，不是透明通路思路本身。
2. C11 只保护“高 SNR、低噪声底、无远端/双讲”的干净采集；对 10 dB 噪声语音无任何改善（NS 净收益仍为负，见 REAL_SPEECH_SMOKE 的噪声分阶段归因：NS-only PESQ 1.135 / STOI 0.594，几乎等于输入）。
3. 仍是 Python 研究包装器，未改 C 源码；落 C 时需要：把 `p10/p90` 统计做成流式（分位数估计或最小值统计），并决定 bypass 时 VAD trace 的语义（当前沿用基线 VAD，未做第二套语义）。
4. `snr_min=18.0` 在 10 条真实干净样本上余量仅 0.23 dB，**是临时阈值**；下一步用更多真实语音（含 16 kHz 源）做校准集/验证集分离后重新定值。

## 5. 证据绑定

| 文件 | 字节 | sha256 |
|---|---:|---|
| `clean_bypass_proc_v6.py.txt` | 5523 | `39adefd0911c16933679e51adaead212be86853adbc383205d40750072634435` |
| `c11-gate-1307.json` | 64931 | `2c21d8cdbce20e231fbe9079bb4053dd80feae7c80d10d4ed59c6442bdbc43c0` |
| `c11-gate-2307.json` | 65116 | `1584aab3660bb6c0ba838862494b1902f5ffdb94a36446d5b722cc25611ee566` |
| `c11-gate-3307.json` | 65003 | `13c2fe918f31c1c03864ea7d8aab3c7f62bf6cdf6bdb062543395795a2c3ba52` |
| `real-ext-c11.json` | 24473 | `1a7428ca76cf2b79456d6454396352f71ad3d3a2858f975825bf71076d83c475` |
| `real-c11-bypass.json` | 4821 | `0670c092986efe168085caa525465914aaf6724a6a1f125376b25356187460f4` |
| `real-stage-attr-noisy.json` | 7997 | `36f1412e59018e602ad17e32c33261b8a49de781046863264faf896c6476a1af` |
| `real_stage_attr_scenario.py.txt` | 3089 | `9dee87b6c44e956d5e1af08a6197862695f916c394d6614074ea99110a292c0a` |
| `real_bypass_probe.py.txt` | 1555 | `7b04f6e3ef69beec50f41ada1d06756079164098449f9ad60ef1e3fefc388767` |
| `criterion_stats.py.txt` | 1208 | `68dbaaec4dff8918c4ff10de96b5d0a45fa1fb6322e1ffcf61bdadf166fd89ff` |

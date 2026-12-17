# P2-C4：残余门槛违规阶段归因（2026-12-17，远端 aiot22）

> 结论先行（**v2 修正版**）：先前版本把双麦用例的**单声道输出**按 `mic_channels=2` 抽稀，导致 BF 读数假性为 −45~−48 dB。修正后：BF 单独的 SI-SDR 仍为 **20~33 dB**，真正把 BF 用例压到约 **4.35 dB** 的是 **AGC 与 NS**，与 clean-capture 的结论一致。C1/C2 透明通路方向正确；残余 p10 应优先修 AGC/NS，不应误判为 BF 算法失效。

- 修正点：`stage_attr.py` 现在把处理器输出按单声道读取，不再按 `mic_channels` 抽稀；证据与脚本哈希全部更新。
- 前置：[P2_C1_CLEAN_BYPASS_20261217.zh-CN.md](P2_C1_CLEAN_BYPASS_20261217.zh-CN.md)、[P2_C2_RENDER_PATH_BYPASS_20261217.zh-CN.md](P2_C2_RENDER_PATH_BYPASS_20261217.zh-CN.md)
- 证据：`docs/research/baselines/20261217-smoke/stage-attribution-{1307,2307,3307}.json`
- 脚本：`docs/research/baselines/20261217-smoke/stage_attr.py.txt`（sha256 `0e600b1bf5f634e3bf59942cdc1419467ddff558206a0f3a723c2568d656e917`）
- 处理器：`build-p1/ap_process_pcm`（Release）；语料 `corpus-{1307,2307,3307}`；对齐沿用 E3 profile-aware 口径

## 1. profile 语义（读数前提）

`examples/process_pcm.c` 中 capture-only 的 profile 是**只保留某阶段**，不是“关闭某阶段”：

| profile | 实际保留阶段 |
|---|---|
| `bf-isolated` | 仅 BF（单声道输入被判无效配置） |
| `vad-isolated` | 仅 VAD（近似透传） |
| `agc-isolated` | 仅 AGC |
| `ns-isolated` | NS + VAD |
| `default` | 全部 capture 阶段（capture-only 下去掉 sync/AEC/RES） |

## 2. 残余违规的逐例来源（三 seed 一致）

| 违规门 | 最坏例 | 实测 |
|---|---|---|
| `min_p10_near_si_sdr_improvement_db` | `stress-nearend-silent-render`（C1） | −230.90 / −230.98 / −230.84 dB；C2 已降为 0 |
| 同上 | `stress-bf-offset-1/3/5`、`bf-offaxis` | −26.2 / −20.3 / −16.7、−12.5 dB（1307，C2 后仍存在） |
| `min_p10_noise_only_attenuation_db` | `bf-offaxis`、`stress-bf-offset-5/3/1` | −1.22~−1.58、−0.75~−1.12、−0.51~−1.04、−0.23~−0.55 dB |
| `max_vad_false_positive_rate` | `stress-ns-nonstationary`、`ns-stationary` | 0.43~0.47、0.38~0.40 |
| `min_vad_f1`（2307 独有） | `stress-doubletalk-quiet` | 0.6462 |

读数：`stress-bf-offset-1/3/5` 输入 SI-SDR 30.51/24.49/20.96 dB、输出均约 4.35 dB。**输出被压到同一电平**，问题在电平整形，不在 BF 对齐。

## 3. 阶段归因（SI-SDR dB，1307；括号为三 seed 范围）

| 用例 | `vad-isolated` | `agc-isolated` | `ns-isolated` | `bf-isolated` | `default` |
|---|---:|---:|---:|---:|---:|
| `clean-capture` | 235.28 | 7.96 (7.96–8.28) | 8.79 (8.67–8.79) | — | 4.38 (4.30–4.43) |
| `stress-nearend-silent-render` | 235.28 | 7.96 (7.96–8.28) | 8.79 (8.67–8.79) | — | 4.38 (4.30–4.43) |
| `stress-bf-offset-1` | 30.51 | 7.87 (7.87–8.20) | 8.84 (8.82–9.07) | 30.16 (29.58–33.01) | 4.35 (4.35–4.41) |
| `stress-bf-offset-5` | 20.96 | 7.29 (7.29–7.59) | 8.39 (8.39–9.13) | 23.04 (23.04–23.60) | 4.35 (4.31–4.39) |
| `stress-ns-nonstationary` | 9.99 (9.61–9.99) | 5.90 (5.71–5.90) | 6.66 (6.10–6.66) | — | 2.78 (2.61–2.78) |
| `stress-doubletalk-quiet` | −6.23 | −6.40 | −1.11 (−1.22–−1.11) | — | −2.03 (−2.12–−2.03) |

判读：

1. **BF 对齐是健康的**：BF-only 在偏移段 23~33 dB，`vad-isolated` 20~30 dB；`bf-offset-5` 的 5 样本偏移虽超过 35 mm 几何标称的 ±3 lag，但估计器仍收敛到 lag=4，SI-SDR 23 dB。原“BF 是主损伤源”的结论由抽稀 bug 造成，**已撤销**。
2. **AGC 是主要坍缩源**：BF 用例 AGC-only 7~8 dB、NS+VAD 8~9 dB、default 4.35 dB。高输入质量被压到固定电平，与 clean-capture 的机理一致。
3. **纯噪段负抑制仍未归因**：负抑制只出现在 default 的 BF 用例；本轮阶段脚本只测近端 SI-SDR/PESQ/STOI，未测逐 profile 噪声门。需补 `noise_only_attenuation_db` 的阶段级度量后再定 BF 是否参与。
4. **噪声/VAD 是另一条线**：`stress-ns-nonstationary` 仅 VAD 9.99 dB，NS+VAD 6.66 dB，default 2.78 dB；VAD FPR 最高的恰是噪声场景。
5. **双讲不完全同因**：`stress-doubletalk-quiet` 的 NS+VAD（−1.11）好于 default（−2.03），说明 AEC/AGC 组合另有损伤。

## 4. 下一步（修正后优先级）

1. **P2-C8（优先）**：给 AGC 增加“输入已达标则不动作”的安全区：当输入电平在目标窗口内且 `far_end_active == 0` 时，跳过 AGC 提升/压缩，只保留 limiter 保护。目标：BF 用例不再从 20~30 dB 掉到 4 dB。
2. **P2-C7（并行）**：按噪声场景调 VAD 阈值与 hangover；目标 `max_vad_false_positive_rate <= 0.25`、2307 `min_vad_f1 >= 0.65`。
3. **P2-C9**：给阶段脚本补 `noise_only_attenuation_db`，定位 BF 用例负抑制是 NS、AGC 还是 BF 本身造成。
4. 三项都完成后再重跑三 seed 草稿门槛；在此之前不讨论默认 ON、版本 bump 或 promotion。

## 5. 证据绑定

| 文件 | sha256 |
|---|---|
| `stage-attribution-1307.json` | `31c012d632b92524512a096468473ad1cc0334e5e56f8bab1f33f5058356e90e` |
| `stage-attribution-2307.json` | `278542dbf9634dd565aea1be018b90a6e6f75b9b007ea8763f03a18c77316983` |
| `stage-attribution-3307.json` | `bc09acc98d2379f09e7824b030553a435aefefd3975d025bde6a7ce36242d2f5` |

复现：先 `cp stage_attr.py.txt stage_attr.py && chmod +x stage_attr.py`，再：

```sh
python3 stage_attr.py \
  /work/aiot03/workbuddy/tmp/corpus-1307/corpus.json \
  /work/aiot03/workbuddy/workspaces/audio-pipeline/build-p1/ap_process_pcm \
  docs/research/baselines/20261217-smoke/stage-attribution-1307.json \
  clean-capture stress-nearend-silent-render stress-bf-offset-1 stress-bf-offset-3 \
  stress-bf-offset-5 bf-offaxis stress-ns-nonstationary ns-stationary \
  stress-doubletalk-quiet stress-doubletalk-strong
```

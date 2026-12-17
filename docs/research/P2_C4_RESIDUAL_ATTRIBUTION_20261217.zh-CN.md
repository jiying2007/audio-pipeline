# P2-C4：残余门槛违规阶段归因（2026-12-17，远端 aiot22）

> 结论先行：C1 透明通路只修好 `clean-capture`；残余 4/5/4 违规不是同一个 bug，而是**三条独立路径**：① 静音 render 下的干净近端（非 capture-only）未被覆盖；② BF 偏移段把 20–30 dB 输入压到约 4 dB，且纯噪段被放大；③ VAD 在稳态/非稳态噪声与双讲下 FPR/F1 不达标。三者需分别立项，不能靠扩 C1 触发条件一次解决。

- 前置：[P2_C1_CLEAN_BYPASS_20261217.zh-CN.md](P2_C1_CLEAN_BYPASS_20261217.zh-CN.md)、[P2_CLEAN_CAPTURE_DIAGNOSIS_20261217.zh-CN.md](P2_CLEAN_CAPTURE_DIAGNOSIS_20261217.zh-CN.md)
- 证据：`docs/research/baselines/20261217-smoke/stage-attribution-{1307,2307,3307}.json`
- 脚本：`docs/research/baselines/20261217-smoke/stage_attr.py.txt`（sha256 `fa2c4874608f0515813fdc8903dae77d24912956998b27219de6c7a9dd3ca22d`）
- 处理器：`build-p1/ap_process_pcm`（Release）；语料 `corpus-{1307,2307,3307}`；对齐沿用 E3 profile-aware 口径

## 1. profile 语义（先纠正读数前提）

`examples/process_pcm.c` 中 capture-only 的 profile 是**只保留某阶段**，不是“关闭某阶段”：

| profile | 实际保留阶段 |
|---|---|
| `bf-isolated` | 仅 BF（单声道输入被判无效配置） |
| `vad-isolated` | 仅 VAD（近似透传） |
| `agc-isolated` | 仅 AGC |
| `ns-isolated` | NS + VAD |
| `default` | 全部 capture 阶段（capture-only 下去掉 sync/AEC/RES） |

因此不能用“bf-isolated 关掉 BF”来解释下表；它是**BF 单独作用**的结果。

## 2. 残余违规的逐例来源（三 seed 一致）

| 违规门 | 最坏例 | 实测 |
|---|---|---|
| `min_p10_near_si_sdr_improvement_db` | `stress-nearend-silent-render` | −230.90 / −230.98 / −230.84 dB |
| 同上 | `stress-bf-offset-1/3/5`、`bf-offaxis` | −26.2 / −20.3 / −16.7、−12.5 dB（1307） |
| `min_p10_noise_only_attenuation_db` | `bf-offaxis`、`stress-bf-offset-5/3/1` | −1.22~−1.58、−0.75~−1.12、−0.51~−1.04、−0.23~−0.55 dB |
| `max_vad_false_positive_rate` | `stress-ns-nonstationary`、`ns-stationary` | 0.43~0.47、0.38~0.40 |
| `min_vad_f1`（2307 独有） | `stress-doubletalk-quiet` | 0.6462 |

读数：`stress-nearend-silent-render` 输入 SI-SDR 235.28 dB、输出 4.38 dB；`stress-bf-offset-1/3/5` 输入 30.51/24.49/20.96 dB、输出均约 4.35 dB。**输出被压到同一个电平**，说明电平整形（AGC/limiter）在 BF/弱参考路径上吞掉了输入质量。

## 3. 阶段归因（SI-SDR dB，1307；括号为三 seed 范围）

| 用例 | `vad-isolated` | `agc-isolated` | `ns-isolated` | `bf-isolated` | `default` |
|---|---:|---:|---:|---:|---:|
| `clean-capture` | 235.28 (235.28–235.28) | 7.96 (7.96–8.28) | 8.79 (8.67–8.79) | — | 4.38 (4.30–4.43) |
| `stress-nearend-silent-render` | 235.28 (235.28–235.28) | 7.96 (7.96–8.28) | 8.79 (8.67–8.79) | — | 4.38 (4.30–4.43) |
| `stress-bf-offset-1` | −48.53 | −39.76 (−37.97–−39.76) | −48.41 (−43.81–−48.41) | −48.15 (−45.18–−48.31) | −41.35 (−37.59–−41.35) |
| `stress-bf-offset-5` | −49.15 | −40.99 (−37.74–−40.99) | −49.56 (−44.40–−49.56) | −47.88 (−44.86–−47.88) | −40.88 (−37.67–−40.88) |
| `stress-ns-nonstationary` | 9.99 (9.61–9.99) | 5.90 (5.71–5.90) | 6.66 (6.10–6.66) | — | 2.78 (2.61–2.78) |
| `stress-doubletalk-quiet` | −6.23 | −6.40 | −1.11 (−1.22–−1.11) | — | −2.03 (−2.12–−2.03) |

判读：

1. **静音 render 漏触发**：`stress-nearend-silent-render` 与 `clean-capture` 的阶段曲线逐位相同，但前者带 `render_audio`、走非 capture-only，C1 的 `capture_only` 条件把它挡在外面。C2 必须以**远端信号能量**而非路径形态判定“无远端语音”。
2. **BF 是主损伤源，但不是唯一**：BF-only 在偏移段 −45~−48 dB；AGC-only −38~−41 dB；default −38~−41 dB。BF 单独已毁掉输入，AGC 又叠加电平压缩。纯噪段负抑制只出现在 BF 用例，应优先修 BF 延迟/几何假设。
3. **噪声/VAD 是另一条线**：`stress-ns-nonstationary` 仅 VAD 时 9.99 dB，NS+VAD 6.66 dB，default 2.78 dB；AGC 单独也掉到 5.90 dB。VAD FPR 最高的恰是噪声场景，不是双讲。
4. **双讲不完全同因**：`stress-doubletalk-quiet` 的 NS+VAD（−1.11）反而好于 default（−2.03），说明 AEC/AGC 组合另有损伤；不能把双讲 F1 直接归给 NS。

## 4. 下一步（各自可独立提交）

1. **P2-C2（扩触发）**：C 配置增加 `clean-bypass` 开关，判定改为 `far_end_energy <= 阈值 && double_talk == 0 && noise_p20 <= 阈值`；capture-only 与非 capture-only 共用；默认 OFF；加单元测试。
2. **P2-C6（BF）**：冻结/回退 `bf-delay-noise-sweep` 相关配置，先做延迟补偿与双麦几何校验；目标：BF 用例输入 20–30 dB 不再被压到 4 dB，纯噪抑制 ≥0 dB。
3. **P2-C7（VAD/噪声）**：按 `ns-nonstationary`、`ns-stationary`、`doubletalk` 分别调 VAD 阈值与 hangover；目标：`max_vad_false_positive_rate <= 0.25`、2307 `min_vad_f1 >= 0.65`（草稿门槛）。
4. 三项都完成后再重跑三 seed 草稿门槛；在此之前不讨论默认 ON、版本 bump 或 promotion。

## 5. 证据绑定

| 文件 | sha256 |
|---|---|
| `stage-attribution-1307.json` | `6a9ec50fbfba743d0dff18f411ce9f8839de9fa041439929b252c08556f7ba01` |
| `stage-attribution-2307.json` | `8e55b2d80562191a3cf9a045ec1f19993fdcf22e4323557be6b005cc803ac047` |
| `stage-attribution-3307.json` | `6bd480ce1a1d0404e2d4730c0bd853c733df5e63b4cce936a9e1cc80987cda50` |

复现：

```sh
python3 /work/aiot03/workbuddy/tmp/p1tools/stage_attr.py \
  /work/aiot03/workbuddy/tmp/corpus-1307/corpus.json \
  /work/aiot03/workbuddy/workspaces/audio-pipeline/build-p1/ap_process_pcm \
  docs/research/baselines/20261217-smoke/stage-attribution-1307.json \
  clean-capture stress-nearend-silent-render stress-bf-offset-1 stress-bf-offset-3 \
  stress-bf-offset-5 bf-offaxis stress-ns-nonstationary ns-stationary \
  stress-doubletalk-quiet stress-doubletalk-strong
```

# P2-C7：VAD 残余违规的决策规则反事实（2026-12-17，远端 aiot22）

> 结论先行：C8 之后剩余的 1/2/1 条违规全部是 VAD（`max_vad_false_positive_rate` 0.469/0.431/0.439 vs 0.25；2307 `min_vad_f1` 0.6462 vs 0.70）。对 15 个带标注用例 × 3 seed 做 19 组决策规则反事实（阈值 / hangover / 启动屏蔽），**没有一组能过门**：最好的是启动屏蔽 45 帧，`minF1=0.690`、`maxFPR=0.185`，仍差 F1 0.01。问题在**概率质量**，不在判决规则；调阈值会同时把 F1 压低。

- 前置：[P2_C8](P2_C8_LEVEL_SAFE_BYPASS_20261217.zh-CN.md)、[P2_C4](P2_C4_RESIDUAL_ATTRIBUTION_20261217.zh-CN.md)
- 证据：`docs/research/baselines/20261217-smoke/vad-counterfactual-20261217.json`（sha256 `58f605e9...`）
- 脚本：`docs/research/baselines/20261217-smoke/vad_counterfactual.py.txt`（sha256 `66748157...`）
- 处理器：`build-p1/ap_process_pcm`（sha256 `a54697b0...`）；语料 `corpus-{1307,2307,3307}`
- 与仓库已有研究的关系：I010 已确认“NS floor → post-NS/post-AGC 波形 → VAD 局部 RMS/crest/noise-ratio”因果链，且预注册候选 `vad-pre-ns-local-observation-v1` 因 **NS-isolated recall 回退** 被拒（`docs/program/iterations/I010-closure.json`）。本实验不重复该候选，也不做阈值网格搜索。

## 1. 方法

从 `run_validation_engine.invoke()` 录制每个带标注用例的逐帧 `vad_probability` 与参考 `vad_labels`（每 seed 15 例，各 400 帧）。用与 `src/enhance/ap_vad.c` 同构的判决器重放，基准规则与处理器实际 `vad_active` **逐帧不一致数为 0**，因此反事实是精确的。

判决器（与源码一致）：`p >= 0.50` 置 hangover=8；`0.35 < p < 0.50` 置至少 6；否则递减。启动屏蔽 = 前 N 帧强制 `p=0`。

## 2. 反事实结果（跨 3 seed × 15 例的最坏值）

| 规则 | min F1（最坏例） | max FPR（最坏例） | 过门 |
|---|---:|---:|---|
| 基准 t=0.35，hold 8/6 | 0.646（doubletalk-quiet） | 0.469（ns-nonstationary） | ❌ |
| 启动屏蔽 5 帧 | 0.649 | 0.415 | ❌ |
| 启动屏蔽 10 帧 | 0.665 | 0.392 | ❌ |
| 启动屏蔽 20 帧 | 0.665 | 0.346 | ❌ |
| 启动屏蔽 30 帧 | 0.671 | 0.269 | ❌ |
| 启动屏蔽 45 帧 | **0.690** | **0.185** | ❌（F1 差 0.010） |
| t=0.40 | 0.623 | 0.400 | ❌ |
| t=0.45 | 0.592 | 0.377 | ❌ |
| t=0.50~0.65 | 0.531 | 0.331 | ❌ |
| hold 6/4 | 0.624 | 0.408 | ❌ |
| hold 4/2 | 0.590 | 0.338 | ❌ |
| hold 2/1 | 0.546 | 0.308 | ❌ |
| t=0.45 + 屏蔽 30 | 0.612 | 0.238 | ❌ |

（完整 19 组见证据 JSON。）

读数：

1. **启动段是 FPR 主项**：`stress-ns-nonstationary` / `ns-stationary` 的 58/52 个 FP 中有 **42~44 个落在前 45 帧**（标注全为噪声）。屏蔽启动能显著降 FPR，但 F1 卡在 0.690。
2. **提高阈值降 FPR 的代价是召回**：t=0.40 起 minF1 掉到 0.623；t≥0.50 后 minF1 只有 0.531。说明语音帧的概率本身就在 0.2~0.5 区间，与噪声帧重叠。
3. **缩短 hangover 无效**：hold 8/6 → 6/4 同时损失 F1，FPR 只降一点。

## 3. 概率为什么不可分（根因）

以 1307 `stress-ns-nonstationary` 为例（`vad_probe.py` / `vad_sim.py` / `mic_rms.py`）：

- 输入噪声帧 RMS 约 −34~−26 dBFS；`ap_vad_init` 把 `noise_rms` 固定为 `1e-3`（约 −60 dBFS），首帧起 `ratio_db` 就高 20~30 dB，`prob` 直接 0.5~1.0。
- 噪声帧上 VAD 误激活后，`noise_rms` 只在 `prob < 0.35` 时更新（或 crest 8~12 dB 的窄通道），于是**噪声底冻结**；同时 NS/AGC 把噪声段输出抬到 −30~−18 dBFS（与语音段 −20~−10 dBFS 重叠），`ratio_db` 继续高，形成自锁。
- 语音段概率中位数只有 0.247（噪声段 p90 0.662），两类分布重叠 → 任何阈值都换不出 F1/FPR 同时达标。

这与 I010 的确认一致：VAD 局部观测挂在 post-NS/post-AGC 增益域上，`NS floor` 一变波形就变；上游 NS `speech_probability` 本身不变。I010 的预注册候选把局部观测改到 pre-NS 域，但 NS-isolated recall 回退 0.037（允许 0.03）被拒。

## 4. 下一步（新候选 C10，需新身份）

按 I010 的 `next_design_constraint`：保留解耦收益、不丢 NS-isolated 召回、不改现有阈值与上游语义。建议假设：

> 在 VAD 局部观测前用 AGC 实际增益（或 limiter 前电平）做**增益补偿**，并在 VAD 未确认语音时允许 `noise_rms` 持续跟踪，使噪声底不依赖 post-NS/post-AGC 绝对电平；阈值与 hangover 保持 0.35/0.50/8/6 不变。

约束：

- 不做参数网格搜索；单假设、单候选身份、新预注册权威（I010 已消耗的种子/预算不得复用）。
- 验收必须同时看 15 个带标注用例的 `min_vad_f1` / `max_vad_fpr`，以及 NS-isolated 召回不回归。
- 在 C10 落地前，C8 的 1/2/1 违规就是当前研究分支的真实状态；不得把草稿门槛改松或把 VAD 权重移出来冒充通过。

## 5. 与 C8 的交互

C8 包装器保留基线的 VAD trace（只在首帧注入 bypass 字段），所以 C8 的 VAD 指标就是基线 VAD 指标；透明通路真正落 C 时，需明确 bypass 时 VAD 走哪条路径（建议保留同一 VAD 观测域定义，避免引入第二套语义）。

## 6. 证据绑定

| 文件 | sha256 |
|---|---|
| `vad-counterfactual-20261217.json` | `f39dcb173a9b491a147429f09cfc6fa70e7fd2c1a8a0d2b577c649f863d701a4` |
| `vad_counterfactual.py.txt` | `66748157b024a5a5af30664734db4e91548c9e9325e44a46423f1026b4b69e1a` |

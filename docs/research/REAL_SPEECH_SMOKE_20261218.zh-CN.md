# 真实语音冒烟：OSR 语料上的基线 / C8 / 分阶段归因（2026-12-18，远端 aiot22）

> 结论先行：合成回归语料（4 个纯音）的结论不能外推到真实语音。在 10 条 Open Speech Repository 真实英语语音（8 kHz 源上采样到 16 kHz）+ 10 条 10 dB SNR 噪声混合上：
> 1. 干净真实语音被基线从 **PESQ 4.644 打到 2.720、STOI 1.000 打到 0.923**；10 dB 噪声语音 **没有改善**（PESQ 1.142→1.154，STOI 0.598→0.541，反而变差）。
> 2. C8 电平安全区在真实语音上 **0/20 触发**（`p50` 全部落在 −39.3~−33.4 dBFS，低于窗口下界 −30 dBFS），输出与基线逐字节相同 ⇒ C8 的窗口是合成语料标定出来的，不具迁移性。
> 3. 分阶段归因（干净真实语音）：恒等通路 PESQ 4.644 / SI-SDR 142.8 dB；仅 NS **PESQ 2.996 / SI-SDR 16.8**；仅 AGC PESQ 3.825 / SI-SDR 7.1；NS+AGC 2.718 / 5.0。**NS 是干净语音感知质量的首要损伤源，AGC 是 SI-SDR 的首要损伤源。**

- 前置：[P2_C4](P2_C4_RESIDUAL_ATTRIBUTION_20261217.zh-CN.md)、[P2_C8](P2_C8_LEVEL_SAFE_BYPASS_20261217.zh-CN.md)、[BASELINE](BASELINE_20261217.zh-CN.md)
- 证据目录：`docs/research/baselines/20261218-real/`

## 1. 语料

- 来源：Open Speech Repository（OSR）美式英语 8 kHz 单声道，10 条 `OSR_us_000_{0010..0019}_8k.wav`，逐条 sha256 见 `corpus-sources.json`。
- 处理：每条取 0.5 s 起 8 s；`scipy.signal.resample_poly(x, 2, 1)` 上采样到 16 kHz；峰值超过 −1 dBFS 时整条归一。**源为 8 kHz 窄带，4 kHz 以上无内容，PESQ-WB 绝对分受带宽上限约束，只作相对比较。**
- 场景（20 例）：
  - `real-speech-clean` ×10：`mic = clean`，capture-only。
  - `real-speech-noisy-10db` ×10：`mic = clean + 语音形噪声`（200–3400 Hz 带通白噪，按全条 RMS 混合到 10 dB SNR，seed 1000+i）。
- 语料清单：`corpus.json`（sha256 `7fd5aaf8…`），音频本体在远端 `tmp/real-speech/corpus/`（10 MB），未入仓。

## 2. 基线 vs C8（20 例，感知指标）

| 指标 | 基线 median | C8 median | 输入 median（`*_in`） |
|---|---:|---:|---:|
| PESQ-WB | 1.8578 | 1.8578 | 2.9034 |
| STOI | 0.7452 | 0.7452 | 0.8306 |
| DNSMOS OVR | 2.253 | 2.253 | 2.633 |
| DNSMOS SIG / BAK / P808 | 3.290 / 2.542 / 2.689 | 同左 | 3.469 / 3.004 / 2.695 |

按场景：

| 场景 | 输入 PESQ | 输出 PESQ | 输入 STOI | 输出 STOI |
|---|---:|---:|---:|---:|
| `real-speech-clean` | 4.644 | **2.720** | 1.000 | **0.923** |
| `real-speech-noisy-10db` | 1.142 | 1.154 | 0.598 | **0.541** |

C8 包装器输出与基线完全一致，因为 bypass 一次都没触发（`real-c8-bypass.json`）：

| 统计 | 实测 | C8 窗口 |
|---|---:|---|
| bypass 次数 | **0 / 20** | — |
| `p20` 范围 | −45.88 ~ **−35.06 dBFS** | ≤ −38 |
| `p50` 范围 | **−39.29 ~ −33.45 dBFS** | −30 ~ −15 |
| `peak` 最大值 | **−3.79 dBFS** | ≤ −6 |

真实语音有大量停顿，整条 `p50` 落在 −33~−39 dBFS；同时部分条目的峰值高于 −6 dBFS。三个条件同时命中在真实语音上几乎不可能。

## 3. 分阶段归因（干净真实语音 ×10，capture-only）

| 通路 | PESQ median | STOI median | SI-SDR median |
|---|---:|---:|---:|
| `vad-isolated`（恒等，无 NS/AGC） | **4.644** | **1.000** | **142.77 dB** |
| `ns-isolated`（仅 NS） | 2.996 | 0.953 | 16.82 dB |
| `agc-isolated`（仅 AGC） | 3.825 | 0.961 | 7.12 dB |
| `default`（NS+AGC） | 2.718 | 0.923 | 5.01 dB |

10 dB 噪声场景同样做分阶段归因（`real-stage-attr-noisy.json`）：

| 通路 | PESQ median | STOI median | SI-SDR median |
|---|---:|---:|---:|
| `vad-isolated`（恒等） | 1.130 | 0.598 | 10.00 dB |
| `ns-isolated`（仅 NS） | 1.135 | 0.594 | 11.08 dB |
| `agc-isolated`（仅 AGC） | 1.116 | **0.533** | 2.76 dB |
| `default`（NS+AGC） | 1.149 | **0.540** | 1.81 dB |

10 dB 噪声下 NS 只把 PESQ 从 1.130 拉到 1.135、STOI 从 0.598 降到 0.594，SI-SDR 改善约 +1.1 dB；AGC 单独就把 STOI 从 0.598 压到 0.533、SI-SDR 压到 2.76 dB。

读数：

1. **NS 单独就把干净语音 PESQ 从 4.64 压到 3.00**，且 10 条全部在 2.78~3.22 之间，没有一条接近输入；这不是某条样本的偶然。NS 在无噪声段仍在做谱衰减/增益调制，对真实语音引入明显失真。
2. AGC 单独对 PESQ 影响较小（3.83），但把 SI-SDR 从 142.8 dB 拉到 7.1 dB（增益随时间变化，逐帧线性拟合残差大）；NS 的 SI-SDR 16.8 dB 也远低于恒等。
3. NS+AGC 叠加后 PESQ 2.72、SI-SDR 5.0，与合成语料上观察到的“调参封顶”一致：问题在算法结构，不在参数。
4. 10 dB 噪声场景基线没有提升 PESQ/STOI，STOI 反而从 0.598 掉到 0.541 —— 现有 NS 对真实噪声语音的净收益为负。

## 4. 对路线图的影响

- **优先级**：真实语音域上 NS 是首要矛盾（干净段失真 + 噪声段无净收益），其次是 AGC 的时变增益。P2 的代际替换应先在真实语音小集上立住，再回到合成回归门。
- **C8 结论修订**：C8 的 1/2/1 违规与“透明通路”只在合成语料成立；在真实语音上 0 触发。若保留透明通路思路，判据不能只看整条电平分位数，至少要加入噪声底/SNR 估计与语音活动占空比，并用真实语音重新标定（新候选身份）。
- **C11 跟进**：已按噪声底 + 估计 SNR 重做判据（`P2_C11_REAL_CALIBRATED_BYPASS_20261218.zh-CN.md`），真实干净语音 9/10 触发并恢复到 PESQ 4.644 / STOI 1.000，合成回归门仍为 1/2/1（仅 VAD）。
- **VAD**：真实语音上的 VAD 需要独立参考标注（不能用合成纯音标注），当前合成语料上的阈值反事实（P2_C7）与 C10 均不应继续外推。
- **数据**：下一步扩到 16 kHz 真实源（OSR 为 8 kHz 窄带），并保留一批未参与调参的真实 holdout。

## 5. 证据绑定

| 文件 | 字节 | sha256 |
|---|---:|---|
| `real-ext-base.json` | 24474 | `fb7080f97723bdb6a19b6137d9a8ffa18a4f179cbc7502528c7b63020d8d7e54` |
| `real-ext-c8.json` | 24509 | `bab27bfadf79fdae53173ae1a1238194dde753a3fb2d37a777a622a6a054d917` |
| `real-stage-attr.json` | 7832 | `bc7ef1ee9bc714928891377e0266b074ef78984978f8ecdc8aba394525c2ec8e` |
| `real-c8-bypass.json` | — | `b22f3d6380a4b8267e92cdbef82117144deec1a15009c226c1ecf55402a25649` |
| `corpus.json` | 11494 | `7fd5aaf8f8ad75f10e33b24deb79ece2868a7099f52df422936433819c97f41b` |
| `corpus-sources.json` | 2003 | `ce27ed2240201ccade929f4beeb26e7419236d4722f40abe671860bf96c8a511` |
| `build_real_corpus.py.txt` | 4926 | `1bfa926b55f8706ce87b97efcf04f7995f42814c9c8ceee3393945e7feb4f86d` |
| `real_stage_attr.py.txt` | 3104 | `f1dc3eba1ce0bcb03a38b9f6b2aa979630c5ac91fd2edec3876ba39878161b18` |
| `real_summary.py.txt` | 1101 | `6e24e0d117161ae729217b0c440a70b91a74e52448b79ba3cc0ce3cffa87a862` |
| `fetch_osr.py.txt` | 1160 | `169aff34ff2a524454afca58aa820685fa3e11b9a4fc861f16a93a7ad88cb8d5` |
| `real_c8_bypass_probe.py.txt` | — | `0adf47cd35edd24912643b26f7a07410d768ee44d624894a7373192bc5df8d15` |

处理器：`build-p1/ap_process_pcm`（基线）；C8 包装器 `clean_bypass_proc_v5.py`（sha256 `dedbe51f…`）。

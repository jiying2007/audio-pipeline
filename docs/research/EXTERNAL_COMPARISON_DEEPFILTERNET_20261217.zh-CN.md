# 外部对照：DeepFilterNet 0.5.6（2026-12-17，远端 aiot22）

> 结论先行：DeepFilterNet 0.5.6 在三 seed 上 21/27 通过、7 条违规；`median_near_si_sdr_improvement_db` −16.3~−16.8 dB，`p10_noise_only_attenuation_db` +19.0~+22.5 dB。但**这个结果不能用来评价 DFN 的好坏**：本回归语料的“干净语音”是 4 个纯音正弦（173/311/487/733 Hz），DFN 把它当噪声压掉了 20 dB（clean-capture）到 50 dB（1 秒后）。同时说明本语料上的 PESQ/STOI/DNSMOS 本身是**域外**的，只能做相对回归指示，不能支撑真实语音结论。

- 源码/版本：DeepFilterNet `v0.5.6` 独立 `deep-filter` 二进制（`x86_64-unknown-linux-musl`，sha256 `70775e25...`），默认内置模型，**纯 NS、无 AEC**
- 包装器：`docs/research/baselines/20261217-smoke/dfn_proc.py.txt`（sha256 `1c18d2d9...`），声明 `algorithmic_latency_ms=33`
- 证据：`docs/research/baselines/20261217-smoke/dfn-evidence.json`（sha256 `c87e97f6...`）
- 语料：`corpus-{1307,2307,3307}`（tier=regression，各 27 例）

## 1. 环境与包装

- `pip install --user deepfilternet==0.5.6` 拉下 `deepfilterlib`，并把 user-site 的 numpy 从 **2.2.6 降到 1.26.4**（`deepfilternet` 要求 `numpy<2`）。降级后 `scipy 1.15.3`、`onnxruntime 1.23.2`、`pesq`、`pystoi` 均可导入，三 seed 感知指标照常跑完。torch 未安装，未使用 Python `df` 模块。
- 包装器把 raw PCM 写临时 wav（双麦取左声道），调用 `deep-filter -o <dir> in.wav`，再读回 16 kHz wav 写 raw PCM；metrics 写 `{"frame":0,"algorithmic_latency_ms":33}`。
- 实测 CLI 输出长度 = 输入 − 480 样本（64000→63520），有效时延/截断在 16 kHz 下不恒定；评测器在 33 ms 声明下锚定 480 样本（搜索窗边界）。对近静音输出该对齐无意义，对噪声用例按 480 对齐计算。

## 2. 三 seed 结果

| 指标 | seed-1307 | seed-2307 | seed-3307 |
|---|---:|---:|---:|
| `passed_cases` / 27 | 21 | 21 | 21 |
| 违规数 | 7 | 7 | 7 |
| `median_near_si_sdr_improvement_db` | −16.30 | −16.82 | −16.83 |
| `p10_near_si_sdr_improvement_db` | −21.96 | −26.34 | −22.53 |
| `p10_noise_only_attenuation_db` | 19.02 | 22.50 | 21.55 |
| `median_erle_db` | 49.78 | 48.91 | 48.99 |
| `min_vad_f1`（DFN 无 VAD，评测器读不到） | 1.0* | 1.0* | 1.0* |
| 全域 PESQ median | 1.078 | 1.100 | 1.157 |
| 全域 STOI median | 0.398 | 0.379 | 0.365 |
| DNSMOS OVR median | 1.719 | 1.702 | 1.671 |
| clean-capture 语音段衰减 | 19.9 dB | 20.6 dB | 21.2 dB |
| clean-capture PESQ / STOI | 2.53 / 0.39 | 1.03 / 0.35 | 3.28 / 0.36 |

\* DFN 无 VAD，trace 只有首行 latency，`vad_f1` 在缺帧时的默认值不代表真实 VAD 性能。

## 3. 为什么结果不可当质量结论

`validation/tools/build_validation_corpus.py::speech_like` 生成的“语音”是 4 个固定频率正弦（173/311/487/733 Hz）+ 3.1 Hz 幅度包络；对真实语音训练的 DFN，它更像窄带噪声。实测（`clean-capture`，16 kHz）：

- 输入 RMS 分块：−31.0 / −22.0 / −20.8 / −36.5 / −22.0 … dBFS
- DFN 输出 RMS：−32.8 / **−45.7 / −70.5 / −88.0 / −71.2 / −72.7 / −72.3 / −79.6** dBFS
- 首秒后输出被压到 −70~−88 dBFS，近乎静音；语音段平均衰减约 20 dB。

因此：

1. 本对照只能证明“在真实语音上训练的神经 NS 会把合成纯音夹具当噪声压掉”，**不能**用于 DFN 与产品/Speex/RNNoise 的质量排序。
2. 本语料的 PESQ/STOI/DNSMOS 同样域外（PESQ 不把纯音当语音，DNSMOS 训练于真实语音）；它们可作为**同一语料内的相对回归指标**，不可作为真实用户体验或对外宣传证据。
3. 任何真实语音/感知结论必须走 `validation/datasets.lock.json` 里的公开真实语料（AEC-Challenge / DNS-Challenge / OpenSLR），而不是 tier=regression 合成夹具。

## 4. 行动项

1. 在报告与方案中明确：**回归夹具 ≠ 感知基准**；对外/晋级证据必须使用真实语音集。
2. 后续外部对照（WebRTC AEC3、AISpeech）优先在真实语音小集上做，避免重复本次的域外问题；若只能在回归夹具上跑，只报门禁相对变化，不报感知结论。
3. 记录环境变更：user-site numpy 现为 1.26.4；后续如需 numpy 2.x 需先移除 deepfilternet。

## 5. 证据绑定

| 文件 | sha256 |
|---|---|
| `dfn-evidence.json` | `c87e97f63892796f8b2b58a4888c136479ff929e4d1d4cc0463bcb2dcda5e095` |
| `dfn_proc.py.txt` | `1c18d2d93cd3dedfcb1be5ed7fba62e8f639a534953c60aee6571d24a2a72550` |
| `deep-filter` 二进制 | `70775e251eee44c0f2451a1e833326cf8bcbbe304d3e7cd12851e6fce72ef7da` |

复现：

```sh
curl -sL https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-x86_64-unknown-linux-musl \
  -o /work/aiot03/workbuddy/tmp/dfn/deep-filter && chmod +x /work/aiot03/workbuddy/tmp/dfn/deep-filter
# 将 dfn_proc.py.txt 复原为 dfn_proc.py 后：
python3 -B validation/tools/run_validation.py \
  --corpus /work/aiot03/workbuddy/tmp/corpus-1307/corpus.json \
  --policy validation/policies/validation-smoke.json \
  --dataset-lock validation/datasets.lock.json \
  --processor /work/aiot03/workbuddy/tmp/p1tools/dfn_proc.py \
  --output /work/aiot03/workbuddy/tmp/dfn-gate-1307.json --source-revision dfn-0.5.6
```

# 16 kHz 真实语音冒烟：基线 / C11 / C14c / 外部 NS 对照（2026-12-20，远端 aiot22）

> 结论先行：用 LibriSpeech dummy validation（16 kHz 原生、单说话人 1272、前 10 条各 4 s）建 20 例真实语音小集（10 干净 + 10 混 10 dB 噪声）：
> 1. 基线在 16 kHz 干净真实语音上 PESQ **4.644 → 2.829**、STOI **1.000 → 0.954**；10 dB 噪声 PESQ 1.094→1.126，但 STOI **0.849 → 0.798**（低于输入）。
> 2. C11 干净旁路恢复 4.644/1.000；C14c（流式干净检测自适应谱底 + C12）拿到 **4.544/0.996**，整体 PESQ 2.843、STOI 0.933、DNSMOS OVR **2.540**（高于输入 2.430），噪声 STOI 0.828。
> 3. 外部对照：RNNoise 两域近乎透明（整体 PESQ 2.9135 / STOI 0.9418 ≈ 输入 2.9137/0.9417）；SpeexDSP 噪声 PESQ **1.359**、STOI **0.857**（高于输入 0.849）；**DeepFilterNet 噪声 PESQ 2.013 / STOI 0.911 / OVR 3.291（≈ 干净参考 3.292）**，且 16 kHz 干净 PESQ 4.186（8 kHz 上采样语料上的 2.095 是悲观值）。

- 前置：[REAL_SPEECH_SMOKE](REAL_SPEECH_SMOKE_20261218.zh-CN.md)（8 kHz OSR）、[EXTERNAL_COMPARISON_REAL_SPEECH](EXTERNAL_COMPARISON_REAL_SPEECH_20261220.zh-CN.md)、[P2_C14](P2_C14_SNR_ADAPTIVE_FLOOR_20261220.zh-CN.md)
- 证据目录：`docs/research/baselines/20261220-libri16k/`
- 局限：**单说话人**（dummy 划分全部为 speaker 1272）、10 条源、每条 4 s、非封存 holdout（只是新的 16 kHz 真实域验证面）；三个外部处理器仍为 capture-only、默认配置，资源开销未测。

## 1. 语料构建

- 源：`hf-internal-testing/librispeech_asr_dummy` 的 `clean/validation-00000-of-00001.parquet`（73 条，16 kHz 原生 FLAC），sha256 `4e69a06f…`。
- 取前 10 条时长 ≥ 4.6 s 的语音，每条从 0.3 s 起截 4.0 s；峰值 > 0.89 时整条归一。
- 场景（20 例）：
  - `real16k-clean` ×10：`mic = clean`；
  - `real16k-noisy-10db` ×10：`mic = clean + 语音形噪声`（200–3400 Hz 带通白噪，按全条 RMS 混到 10 dB SNR，seed 2000+i）。
- 清单：`corpus.json`（sha256 `4bfce0d1…`）、`sources.json`（含每条 FLAC sha256 与 speaker_id）；音频本体在远端 `tmp/real-speech/libri16k/corpus/`（5.2 MB），未入仓。

## 2. 总体结果（20 例，中位）

| 处理器 | PESQ | STOI | DNSMOS OVR | DNSMOS BAK | DNSMOS SIG | P808 |
|---|---:|---:|---:|---:|---:|---:|
| 输入（`*_in`） | 2.9137 | 0.9417 | 2.430 | 2.794 | 3.390 | 3.087 |
| 基线 | 1.8950 | 0.8712 | 2.431 | 2.751 | 3.408 | 3.050 |
| C11（旁路） | **2.9500** | 0.9155 | 2.420 | 2.720 | 3.413 | 3.062 |
| C14c（流式自适应谱底+C12） | 2.8427 | 0.9331 | 2.540 | 2.852 | 3.469 | 3.168 |
| RNNoise | 2.9135 | 0.9418 | 2.650 | 3.041 | 3.463 | 3.253 |
| SpeexDSP | 2.6524 | **0.9438** | 2.723 | 3.137 | 3.448 | 3.510 |
| DeepFilterNet | 2.9084 | **0.9704** | **3.291** | **4.132** | **3.502** | **3.754** |

## 3. 按场景（中位）

### 3.1 干净 16 kHz 真实语音（`real16k-clean` ×10）

| 处理器 | PESQ | STOI | OVR | BAK |
|---|---:|---:|---:|---:|
| 输入 | 4.6439 | 1.0000 | — | — |
| 基线 | 2.829 | 0.954 | — | — |
| C11 | **4.6439** | **1.0000** | — | — |
| C14c | 4.544 | 0.996 | — | — |
| RNNoise | 4.629 | 1.000 | — | — |
| SpeexDSP | 3.994 | 0.990 | — | — |
| DeepFilterNet | 4.186 | 1.000 | — | — |

### 3.2 10 dB 噪声 16 kHz 真实语音（`real16k-noisy-10db` ×10）

| 处理器 | PESQ | STOI | OVR | BAK |
|---|---:|---:|---:|---:|
| 输入 | 1.094 | 0.849 | — | — |
| 基线 | 1.126 | 0.798 | — | — |
| C11 | 1.126 | 0.798 | — | — |
| C14c | 1.125 | 0.828 | — | — |
| RNNoise | 1.112 | 0.848 | — | — |
| SpeexDSP | 1.359 | **0.857** | — | — |
| DeepFilterNet | **2.013** | **0.911** | **3.291** | **4.132** |

## 4. 解读

1. **基线在 16 kHz 真实语音上同样伤干净、噪声域净收益≈0**：干净 PESQ −1.82、STOI −0.046；10 dB 噪声 STOI 低于输入 0.051、PESQ 仅 +0.032。与 8 kHz OSR 结论一致。
2. **C14c 在两个域都优于基线且不改延迟**：干净 PESQ 4.544（达输入 98%）、噪声 STOI +0.030、整体 DNSMOS OVR 2.540 > 输入 2.430；与 8 kHz OSR 上 4.268/0.987 一致，说明流式干净检测有跨语料一致性（但阈值仍需更多说话人重标）。
3. **RNNoise 近乎恒等**：干净 4.629/1.000、噪声 1.112/0.848，整体与输入逐位接近；轻量、可作为噪声通路的低风险基线，但噪抑收益很小（OVR 2.650 vs 输入 2.430）。
4. **SpeexDSP 噪声域 STOI 最高（0.857，超过输入）**、OVR 2.723；干净损失 PESQ 0.65，若与 C14c 干净门控组合可避免。
5. **DFN 是最强噪声域参考**：噪声 PESQ 2.013（+0.92）、STOI 0.911、OVR 3.291（与干净参考 3.292 持平），整体 STOI 0.9704；干净 PESQ 4.186 只损失 0.46。8 kHz 上采样语料上 clean 2.095 的结论是 8 kHz 带宽/上采样造成的悲观值，**修订此前“DFN 不能裸用于干净段”的强结论为“8 kHz 语料上会伤干净，16 kHz 原生语料仅小幅损失”**。
6. **组合上界**：C11/C14c 干净侧 + DFN 噪声侧可同时拿到干净 ≈4.6 与噪声 ≈2.0，整体 PESQ 中位约 (4.64+2.01)/2 ≈ 3.3、STOI ≈0.95、OVR ≈3.2；但 DFN 资源开销与实时性未测，嵌入式可行性需单独评估。

## 5. 下一步

- 多说话人 16 kHz 校准/验证划分（当前单说话人，不能作为独立 holdout）；
- C15 门控混合（C14c 干净检测 + Speex/RNNoise/DFN 噪声通路）在 16 kHz 语料上实测，并测 CPU/RSS/延迟；
- 16 kHz 真实语音上的 VAD 参考标注（WebRTC VAD 或人工），替代 8 kHz 上采样语料上的结论；
- 合成回归门保留为防退化，真实域（OSR + Libri16k）作为并列验收面，待积累后冻结阈值。

## 6. 证据绑定

| 文件 | 字节 | sha256 |
|---|---:|---|
| `corpus.json` | 12416 | `4bfce0d18f5c9f76362516062bcc7310a9ae181da62010b8ca6a7ab52116ee68` |
| `sources.json` | 2397 | `5f0da6650f24939e4185172c174bb971012c221cac75490dcc5008eed5f2fdaf` |
| `libri16k-ext-base.json` | 24473 | `06cf452363a7ccbac1c68fd10591388963e533023b6982c96fcd531ed926cbca` |
| `libri16k-ext-c11.json` | 24413 | `7574a9e710b5c7258e023d4fc0b68a7517d3e4c9bf97ef50309171335e6697bf` |
| `libri16k-ext-c14c.json` | 24454 | `0a93dcb839f5e8a4ee7d3c2fd5c45772c9a7458e825dd6115532e15a0bfe18f0` |
| `libri16k-ext-rnnoise_v2.json` | 24419 | `d709e41804a5b45f37fb2de1dfe20d043f93fc7634e4b79af6f456cb651da7b5` |
| `libri16k-ext-speex.json` | 24412 | `dccf6daf061c04dcb3bbb3912bec1b1231b60a1d3502276223f3d37aacead90b` |
| `libri16k-ext-dfn.json` | 24410 | `b25898260fdb04ba6b7e4dd10ae393cc45d80757f806c5a07e215086be0c3375` |
| `build_libri16k_corpus.py.txt` | 5185 | `5e9a0248445d5c55e5d5a1ab32c1259c240727fd5368d378e67e3044f678ad41` |
| `fetch_libri16k.py.txt` | 997 | `e94a936dd287c9a2256b93c1a7187e472b6d5f8ea0d507eb24048a5e6794d661` |
| `run_libri16k_eval.py.txt` | 1042 | `13cc0e598b6cc2990b5ecd2e87fbb4d3202e67fc81f4f583eeafc9baad598807` |
| `real_summary.py.txt` | 1101 | `6e24e0d117161ae729217b0c440a70b91a74e52448b79ba3cc0ce3cffa87a862` |

处理器：基线 `build-p1/ap_process_pcm` sha256 `a54697b0…`；C14c `build-c14b/ap_process_pcm` sha256 `f6923e88…`；C11 `clean_bypass_proc_v6.py` sha256 `39adefd0…`；RNNoise `rnnoise_proc_v2` sha256 `83c8b0dd…`；Speex `speex_proc` sha256 `d344fb95…`；DFN `dfn_proc.py` sha256 `9d0041d4…`。

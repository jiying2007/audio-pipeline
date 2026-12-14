# FE-F10-14 公开会议语音活动诊断

[实验约定](FE_F10_14_PLAN.zh-CN.md) · [逐组指标与源文件 SHA-256](FE_F10_14.results.json)

在三场独立评测会议的前 180 秒中，开启 AGC 后六组词外活动率均上升。IS1009a 两种配置同时出现词内命中减少。保留默认增益设置，不用评测集调参。后续可在独立开发输入上检验 VAD 从增益前取信号的影响，同时核验输出音量与削波。

每条 18,000 帧。下表净变化均为开启减关闭。远端全零，MDF 与 NLMS 逐组指标相同，只列一次。

| 会议 | 配置 | 词内帧 | 净命中 | 净词外活动 | 词外活动率变化（百分点） | F1 关 | F1 开 |
|---|---|---:|---:|---:|---:|---:|---:|
| ES2004a | call | 11406 | 26 | 69 | 1.046 | 0.52330 | 0.52341 |
| ES2004a | assistant | 11406 | 18 | 56 | 0.849 | 0.52333 | 0.52320 |
| IS1009a | call | 9780 | -231 | 189 | 2.299 | 0.58119 | 0.55485 |
| IS1009a | assistant | 9780 | -121 | 181 | 2.202 | 0.58203 | 0.56541 |
| TS3003a | call | 13360 | 58 | 76 | 1.638 | 0.45363 | 0.45659 |
| TS3003a | assistant | 13360 | 11 | 65 | 1.401 | 0.45362 | 0.45295 |

IS1009a CALL 新增命中 589、丢失 820，词外新增 261、丢失 72。固定补偿一帧后净命中 −234，净词外活动 +192。所有组合的净变化方向保持。直接逐帧中点比较与按区间切片生成的 54,000 个标签一致。三场前缀均无零时长词。两轮各 24 次处理的完整结果一致。独立音频时长合计 9 分钟。

词外可含非词发声，词内也可有停顿。指标只描述与词时段的一致性，不能认定具体帧为人耳误报，也不能外推至双讲或远场。三份 Array1-01 在官方路径均返回 503，备用地址返回 404，未获得可核验的同源文件，通道配对为 0/3。未用耳麦混合模拟阵列。

## 复现

AMI Consortium / University of Edinburgh，Jean Carletta 等，The AMI Meeting Corpus: A Pre-announcement，MLMI 2005，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。仅提取前缀并聚合词时段，未分发音频及转写。将以下文件按原名放在 /tmp/ap14-ami。

- [官方手工标注 1.6.2](https://groups.inf.ed.ac.uk/ami/AMICorpusAnnotations/ami_public_manual_1.6.2.zip) 与 [TS3003a 混合耳麦](https://groups.inf.ed.ac.uk/ami/AMICorpusMirror/amicorpus/TS3003a/audio/TS3003a.Mix-Headset.wav)。
- ES2004a 和 IS1009a 官方地址返回 503，使用 [FluidInference 固定镜像](https://huggingface.co/datasets/FluidInference/ami-corpus-mirror/tree/722d8891643e1e4dc62cfd0d198fa05a1646c3cc/sdm/) 下两份同名 Mix-Headset.wav。三份 WAV 的 SHA-256 均与该版本 LFS 对象一致。

```sh
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf14 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_NS_ESTIMATOR=EMA
rtk cmake --build /tmp/ap6-mdf14 --target f10_level f10_meeting --parallel 4
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms14 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=NLMS -DAP_NS_ESTIMATOR=EMA
rtk cmake --build /tmp/ap6-nlms14 --target f10_level f10_meeting --parallel 4
rtk proxy python3 -B tests/research/f10_reference/test_meeting.py
rtk proxy python3 -B tests/research/f10_reference/meeting.py /tmp/ap14-ami /tmp/ap6-mdf14 /tmp/ap6-nlms14
rtk proxy python3 -B tests/research/f10_reference/level.py /tmp/ap13-p808 /tmp/ap6-mdf14 /tmp/ap6-nlms14
```

最后一项沿用[第十三批](FE_F10_13_RESULTS.zh-CN.md)的 P.808 输入，48 kHz 旧结果一致。边界及负测 5/5。既有主机构建目录重复 CTest，两个后端常规各 65/65、单麦各 61/61。新增探针仅在研究工程内编译。没有新 ARM 实测或真机数据。

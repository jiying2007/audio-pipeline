# 第四十五批 AMI 双通道实录分量评价

[预注册](FE_F10_45_PLAN.zh-CN.md) · [原始文件和程序身份](FE_F10_45_INPUTS.json) · [逐视图结果](FE_F10_45.results.json)

从 [AMI 官方场景会议 SC 划分](https://groups.inf.ed.ac.uk/ami/corpus/datasets.shtml)取 ES2014a 和 TS3007a。按[官方下载说明](https://groups.inf.ed.ac.uk/ami/download/)使用同一阵列 Array1 的 01、02 两路及手工标注 1.6.2。AMI Consortium / University of Edinburgh，Carletta 等，MLMI 2005，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。仅做评价，裁取、缩放并合成注入，不分发语音、身份和转写。

四个 WAV 均直接来自爱丁堡大学。TS3007a 第二路首次未取到，单独重试成功。文件均为 16 kHz PCM16 单声道，ES 两路各 18384214 样点，TS 两路各 25749504 样点，逐对等长非重复。按文件位置配对，无独立硬件时钟证据。两场 8 个全局说话人编号互异，且与第 19 批 12 个编号不重叠。每人保留首个合格 2 秒窗口，单个标注者的词覆盖 150 至 200 帧。通道零延迟归一化内积为 0.726 至 0.988。

## 原始配对与复制对照

用共同峰值缩放两路，不做人工时移。第 35 批使用真实第二路时，相对复制第一路，ES 有 26/32 个视图改变输出，TS 有 29/32 个。对应的限幅频点帧计数分别从 867 降至 329、从 1502 降至 95。复制对照逐字节重现第 33 批。各视图第一路在近端注入后的双讲标志均为零。

| 批次 | 峰值 | 双项改善 | 不变 | 双项退化 | 混合 | 平均投影增量 | 平均误差变化 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 33 | 750 | 23 | 9 | 0 | 0 | 0.0003692 | -0.0005004 |
| 33 | 3000 | 32 | 0 | 0 | 0 | 0.0011239 | -0.0009282 |
| 35 | 750 | 13 | 19 | 0 | 0 | 0.0000957 | -0.0001292 |
| 35 | 3000 | 22 | 10 | 0 | 0 | 0.0002356 | -0.0001919 |
| 43 | 750 | 23 | 9 | 0 | 0 | 0.0005305 | -0.0008391 |
| 43 | 3000 | 32 | 0 | 0 | 0 | 0.0015039 | -0.0017582 |
| 44 | 750 | 22 | 9 | 0 | 1 | 0.0002849 | -0.0003480 |
| 44 | 3000 | 28 | 0 | 2 | 2 | 0.0009481 | -0.0006467 |

第 33、43、44 批仅使用第一路，第 35 批读取第二路。各自与正常 EMA 比较，投影增加且相对误差下降计为双项改善。结果数组按投影、相对误差排列。四个候选都使用同一组合成播放与回声，目标是第一路完整的实录分量，包含房间声学及背景。64 个视图不是 64 个独立说话人。未作参数选择、真实双讲或物理设备结论。

## 复现

按第 14 批准备标注，在 /tmp/ap45-array 保存下列官方原名文件，使用第 33、35、43、44 批构建。输入锁为此次下载后计算的 SHA256，不属于上游签名。两个 Release 结果一致，拒绝错误哈希。主机标准和单麦两后端分别通过 65 和 61 项。

- [ES2014a.Array1-01.wav](https://groups.inf.ed.ac.uk/ami/AMICorpusMirror/amicorpus/ES2014a/audio/ES2014a.Array1-01.wav)
- [ES2014a.Array1-02.wav](https://groups.inf.ed.ac.uk/ami/AMICorpusMirror/amicorpus/ES2014a/audio/ES2014a.Array1-02.wav)
- [TS3007a.Array1-01.wav](https://groups.inf.ed.ac.uk/ami/AMICorpusMirror/amicorpus/TS3007a/audio/TS3007a.Array1-01.wav)
- [TS3007a.Array1-02.wav](https://groups.inf.ed.ac.uk/ami/AMICorpusMirror/amicorpus/TS3007a/audio/TS3007a.Array1-02.wav)

```sh
rtk proxy python3 -B tests/research/f10_reference/array_transfer.py /tmp/ap14-ami /tmp/ap45-array /tmp/ap6-mdf33 /tmp/ap6-nlms33 /tmp/ap6-mdf35 /tmp/ap6-nlms35 /tmp/ap-limit43 /tmp/ap-limit44
```

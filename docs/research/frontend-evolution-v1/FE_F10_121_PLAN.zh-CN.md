# FE-F10-121 快速起声例外的 AMI 独立复测

基线 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b，第 120 批 c746cafd6b31e1095105096917cbf90b43d7c126c17fbbc4e89d9905c8bded61。候选 Release 3d3085749ffbe2eefb95490a6946327f6c10e2bf699eda2f645841ff81380712，消毒 d498e7ee06548fe9c841ade4c4e80d2f43f33805f751042985855b404551dfa8。沿用第 117 批脚本、数据与 81、90 对照。仅更换候选。假设相对 90 无新增失败。语音 Δ SI-SDR ≥−0.3 dB，三秒后中高频各 ≥3 dB，配对和复制分列，逐项核对第 91 批对照。各 64 个单窗和连续视图，运行两轮，Release 与消毒字节一致，原超时，主机四组回归。

[AMI Meeting Corpus](https://groups.inf.ed.ac.uk/ami/corpus/license.shtml) 按 CC BY 4.0，沿用第 45 批来源和第 91 批混合处理。仅评价，禁止调参，不增加新独立样本，不提交语料。

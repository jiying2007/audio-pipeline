# 第三十九批保护差分优先

[预注册](FE_F10_39_PLAN.zh-CN.md) · [逐视图结果](FE_F10_39.results.json) · [父候选](FE_F10_38_RESULTS.zh-CN.md)

只改变超限时的输出方向。正常分支为 b，保护分支为 p，将 p−b 保留，b 按允许功率与保护功率之比衰减，最后在相同上限内归一化。两路差分来自不同噪声跟踪状态，并非已分离的干净语音。

| 弱声 | 配置 | 第 38 批投影增量 | 本批投影增量 | 本批相对误差变化 |
|---|---|---:|---:|---:|
| MDF | CALL | +0.017039 | +0.017728 | −0.022678 |
| MDF | ASSISTANT | +0.018088 | +0.018645 | −0.020981 |
| NLMS | CALL | +0.016317 | +0.016724 | −0.020067 |
| NLMS | ASSISTANT | +0.015452 | +0.015555 | −0.017244 |

均为晚段相对正常输出。四个弱声视图有所改善，仍低于 +0.03。原五场景 16/20，追加同波形干扰 4/4，四个干扰晚段均约 +0.299998 dB。9600 帧均未超过功率上限。保留失败，不能将仅能量约束视为对干扰的识别。

## 独立评价

沿用[第三十八批评价范围](FE_F10_38_VALIDATION.zh-CN.md)和原归属。AMI Consortium / University of Edinburgh [混合耳麦](https://groups.inf.ed.ac.uk/ami/download/)与 Microsoft [P.808 math](https://github.com/microsoft/P.808/blob/83b5ce8c3c8654a74fbae2d6171e11018636a5a8/README.md#audio-clips-license) 均按 CC BY 4.0 使用。数值相对正常分支，改善要求投影增加和相对误差下降。

| 材料 | 峰值 | 改善 | 不变 | 平均投影变化 | 平均误差变化 |
|---|---:|---:|---:|---:|---:|
| AMI | 750 | 40 | 8 | 0.0010690 | -0.0014048 |
| AMI | 3000 | 46 | 2 | 0.0030772 | -0.0027068 |
| P808 | 750 | 8 | 0 | 0.0002637 | -0.0003533 |
| P808 | 3000 | 8 | 0 | 0.0011263 | -0.0008601 |

相对第 38 批，四档平均投影增量均略低。没有把外部评价反馈给候选。112 个相关视图仍只来自 14 个片段。

## 复现

准备[第三十八批](FE_F10_38_RESULTS.zh-CN.md)的构建、语料及父程序。每轮逐项复现原指标和限幅帧数。400 个向量含静音、反相和大动态范围，398 个触发限幅，最大相对方向误差低于 3.24e−8。压力输入、未来扰动和旁路检查通过。开发两次 Release 和一次 ASan/UBSan 一致。标准和单麦各后端通过 65 和 61 项。未测设备资源。

```sh
rtk proxy cc -std=c11 -O3 -Wall -Wextra -Werror tests/research/f10_reference/power_direction.c -lm -o /tmp/ap-limit39
rtk proxy cc -std=c11 -O3 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie -no-pie tests/research/f10_reference/power_direction.c -lm -o /tmp/ap-limit39san
rtk proxy python3 -B tests/research/f10_reference/direction_analysis.py /tmp/ap-limit39 /tmp/ap-limit38 /tmp/ap6-mdf33 /tmp/ap6-nlms33
rtk proxy python3 -B tests/research/f10_reference/direction_analysis.py /tmp/ap-limit39san /tmp/ap-limit38san /tmp/ap6-mdfsan33 /tmp/ap6-nlmssan33
rtk proxy python3 -B tests/research/f10_reference/power_transfer.py /tmp/ap-limit39 /tmp/ap14-ami /tmp/ap10-p808 /tmp/ap6-mdf33 /tmp/ap6-nlms33
```

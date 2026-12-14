# 第四十三批帧内高通相位补偿

[预注册](FE_F10_43_PLAN.zh-CN.md) · [逐例数据](FE_F10_43.results.json)

原五场景 18/20，附加干扰 4/4。MDF 两组弱声通过，NLMS 两组的晚段投影增量仍低于 +0.03。相位补偿只对超限帧生效，使用 160 点实值傅里叶基，按已知 80 Hz 高通的单位模共轭响应逐频点旋转。保留 DC 和 Nyquist。整帧仅使用当前样点，没有干净近端输入。

弱声接缝比全部增大，周期延拓存在边界风险。当前直接计算傅里叶基仅为主机研究实现，未经 ARM 性能验证。

## 开发复核

| 后端 | 配置 | 弱声投影增量 | 晚段误差变化 | 第 39 批接缝比 | 本批接缝比 |
|---|---|---:|---:|---:|---:|
| MDF | call | 0.030534 | -0.048290 | 1.031958 | 1.834987 |
| MDF | assistant | 0.033867 | -0.051424 | 0.904463 | 1.770791 |
| NLMS | call | 0.028011 | -0.042641 | 1.015620 | 1.527010 |
| NLMS | assistant | 0.028034 | -0.042201 | 0.943320 | 1.510253 |

投影和误差均相对正常 EMA。接缝比取输出第 201 至 399 帧的相邻帧边界差分均方除以帧内一阶差分均方，只表示边界跳变程度，不代替听测。开发逐项复现父臂 24 个视图，功率受限帧数和基线不变，9600 帧均满足原上限。两轮 Release 和一次 ASan/UBSan 相同，异常输入、旁路和未来扰动检查通过。独立 NumPy 数值检查 400 帧，398 帧超限，最大相对误差 4.212077e-7。主机标准和单麦两后端各通过 65 和 61 项。

## 公开复测

按[第三十八批验证合同](FE_F10_38_VALIDATION.zh-CN.md)进行单次评价，改善要求投影增加且相对误差下降。来源为 AMI Consortium / University of Edinburgh [混合耳麦](https://groups.inf.ed.ac.uk/ami/download/) 和 Microsoft [P.808 math](https://github.com/microsoft/P.808/blob/83b5ce8c3c8654a74fbae2d6171e11018636a5a8/README.md#audio-clips-license)，按 CC BY 4.0 使用，不分发音频。112 个视图使用相同的 14 个合成注入片段，不能用于调参或推断主观音质。

| 来源 | 峰值 | 改善 | 持平 | 双项退化 | 混合 | 平均投影变化 | 平均误差变化 |
|---|---|---:|---:|---:|---:|---:|---:|
| AMI | 750 | 40 | 8 | 0 | 0 | 0.0020798 | -0.0034265 |
| AMI | 3000 | 46 | 2 | 0 | 0 | 0.0062055 | -0.0089634 |
| P808 | 750 | 8 | 0 | 0 | 0 | 0.0003161 | -0.0004582 |
| P808 | 3000 | 8 | 0 | 0 | 0 | 0.0012855 | -0.0011786 |

## 复现

先按第三十九批准备程序和数据，再运行以下命令。

```sh
rtk proxy cc -std=c11 -O3 -Wall -Wextra -Werror tests/research/f10_reference/power_phase.c -lm -o /tmp/ap-limit43
rtk proxy cc -std=c11 -O3 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie -no-pie tests/research/f10_reference/power_phase.c -lm -o /tmp/ap-limit43san
rtk proxy python3 -B tests/research/f10_reference/phase_compensation.py /tmp/ap-limit43 /tmp/ap-limit39 /tmp/ap6-mdf33 /tmp/ap6-nlms33
rtk proxy python3 -B tests/research/f10_reference/phase_compensation.py /tmp/ap-limit43san /tmp/ap-limit39san /tmp/ap6-mdfsan33 /tmp/ap6-nlmssan33
rtk proxy python3 -B tests/research/f10_reference/power_transfer.py /tmp/ap-limit43 /tmp/ap14-ami /tmp/ap10-p808 /tmp/ap6-mdf33 /tmp/ap6-nlms33
```

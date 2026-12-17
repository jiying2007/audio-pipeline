# 第四十四批跨帧分数延迟

[预注册](FE_F10_44_PLAN.zh-CN.md) · [逐例数据](FE_F10_44.results.json) · [上界合同](FE_F10_44_BOUND.zh-CN.md) · [上界复算](FE_F10_44_BOUND.results.json)

开发仍为 22/24。原五场景 18/20，追加干扰 4/4。四组弱声接缝比均低于第 43 批的 1.51 至 1.83，但 MDF ASSISTANT 仍高于第 39 批。NLMS 两组均未达到投影目标。外部评价出现三组 AMI 双项退化和六组混合结果，保留失败。

在功率超限帧，用当前差分优先向量最强非直流非 Nyquist 的 160 点 DFT 频率求高通相角和对应采样延迟。相对功率差在 1e−11 以内的并列峰取较低频。读取当前和上一帧末尾 40 点未补偿历史，线性插值后按原能量上限归一。单流主机探针，不具备多实例状态隔离或真机性能证据。

## 固定干预时机的上界

四组晚段均有 99/99 帧触发限制，旁路帧数为零。按第 42 批方法只旋转触发帧的目标正交平面，NLMS 两配置增量上界为 0.034952 和 0.032756。若完全对齐并使用原功率上限，分别为 0.036391 和 0.033930。两次复算一致。固定超限集合造成目标不可达的假设未获支持。理想相位需要目标分量，不是可用在线输入。

```sh
rtk proxy python3 -B tests/research/f10_reference/active_bound.py /tmp/ap-limit44 /tmp/ap6-mdf33 /tmp/ap6-nlms33
```

## 开发复核

| 后端 | 配置 | 弱声投影增量 | 晚段误差变化 | 第 39 批接缝比 | 本批接缝比 |
|---|---|---:|---:|---:|---:|
| MDF | call | 0.030715 | -0.048652 | 1.031958 | 0.949126 |
| MDF | assistant | 0.034057 | -0.051804 | 0.904463 | 0.921391 |
| NLMS | call | 0.028339 | -0.043297 | 1.015620 | 0.906219 |
| NLMS | assistant | 0.028328 | -0.042789 | 0.943320 | 0.854029 |

投影和误差均相对正常 EMA。接缝比取输出第 201 至 399 帧的相邻帧边界差分均方除以帧内一阶差分均方，只表示边界跳变程度，不代替听测。开发逐项复现父臂 24 个视图，功率受限帧数和基线不变，9600 帧均满足原上限。两轮 Release 和一次 ASan/UBSan 相同，异常输入、旁路和未来扰动检查通过。独立 NumPy 数值检查 400 帧，398 帧超限，最大相对误差 3.347734e-8。主机标准和单麦两后端各通过 65 和 61 项。

## 公开复测

按[第三十八批验证合同](FE_F10_38_VALIDATION.zh-CN.md)进行单次评价，改善要求投影增加且相对误差下降。来源为 AMI Consortium / University of Edinburgh [混合耳麦](https://groups.inf.ed.ac.uk/ami/download/) 和 Microsoft [P.808 math](https://github.com/microsoft/P.808/blob/83b5ce8c3c8654a74fbae2d6171e11018636a5a8/README.md#audio-clips-license)，按 CC BY 4.0 使用，不分发音频。112 个视图使用相同的 14 个合成注入片段，不能用于调参或推断主观音质。

| 来源 | 峰值 | 改善 | 持平 | 双项退化 | 混合 | 平均投影变化 | 平均误差变化 |
|---|---|---:|---:|---:|---:|---:|---:|
| AMI | 750 | 40 | 8 | 0 | 0 | 0.0010680 | -0.0014028 |
| AMI | 3000 | 41 | 2 | 3 | 2 | 0.0026631 | -0.0018786 |
| P808 | 750 | 8 | 0 | 0 | 0 | 0.0001364 | -0.0000988 |
| P808 | 3000 | 4 | 0 | 0 | 4 | 0.0007526 | -0.0001127 |

## 复现

先按第三十九批准备程序和数据，再运行以下命令。

```sh
rtk proxy cc -std=c11 -O3 -Wall -Wextra -Werror tests/research/f10_reference/power_delay.c -lm -o /tmp/ap-limit44
rtk proxy cc -std=c11 -O3 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie -no-pie tests/research/f10_reference/power_delay.c -lm -o /tmp/ap-limit44san
rtk proxy python3 -B tests/research/f10_reference/delay_compensation.py /tmp/ap-limit44 /tmp/ap-limit39 /tmp/ap6-mdf33 /tmp/ap6-nlms33
rtk proxy python3 -B tests/research/f10_reference/delay_compensation.py /tmp/ap-limit44san /tmp/ap-limit39san /tmp/ap6-mdfsan33 /tmp/ap6-nlmssan33
rtk proxy python3 -B tests/research/f10_reference/power_transfer.py /tmp/ap-limit44 /tmp/ap14-ami /tmp/ap10-p808 /tmp/ap6-mdf33 /tmp/ap6-nlms33
```

# 第二十三批双麦正向频谱精度和内存复用

[差分实验](FE_F10_23_PLAN.zh-CN.md) · [正向变换](FE_F10_23_FORWARD.zh-CN.md) · [共享表](FE_F10_23_TABLE.zh-CN.md) · [结果及源码身份](FE_F10_23.results.json)

## 主要结果

原失败输入为 4 kHz 反相正弦，第一麦峰值 1024，第二麦峰值从静止的 32766 增至活动时的 32767。固定同源校准后，第二十二批末级加宽的最大误差为 0.103042。单独在拆分双麦和求差分功率时加宽，误差升至 0.104019，按合同停止该臂。回到末级加宽对照，把正向变换的窗乘、64 点蝶形和五路重组统一在 double 中完成再写回 float，最大误差降至 0.034467。结果支持正向计算精度会影响误差，不能据此定位到单个蝶形。逆变换保留原单精度路径。

每个流的正逆变换顺序执行，工作区通过 union 复用。完整表方案相对 64720 B 基线仅节省 2888 B，原压缩目标失败。随后用 161 个正弦值按象限计算窗和旋转因子。复用表后每流共 51600 B，相对基线节省 13120 B，比上批中心化方案多 8 B。没有额外堆申请。离线校准程序使用未压缩历史，完整表和共享表对应的主机状态分别为 74960 和 64728 B，均不计作在线状态。

| 方案 | 每流 B | ARM text B | 处理静态栈 B | 8 条边界最大误差 |
|---|---:|---:|---:|---:|
| 第二十二批末级加宽 | 51592 | 3908 | 208 | 0.103043 |
| 正向完整表 | 61832 | 4076 | 200 | 0.034467 |
| 正向共享表 | 51600 | 4756 | 192 | 0.034467 |

误差上取整到六位小数。栈为 GCC 单函数静态值，不含调用链。共享表比完整表增加 680 B 代码。ARM 未执行，不推断双精度运算或象限映射的实际成本。

## 判定与复现

完整表和共享表分别通过 177 项数值比较（最大样点差 0.051412、最大指标差 0.000002167 dB）、8 项同源校准边界、4 项零静止功率长流（最大样点差 0.053712），重复输出 JSON 一致。原校准压力脚本对候选也逐项达标，但联合 met 仍为 false，因 32 位基线峰值 128 的误差为 0.145540。完整表另因节省不足 12288 B 退出 1，保留失败。脚本现在会在该失败前打印测量值。默认与末级加宽对照复跑和上批一致。

4 个运动窗口及 24 条本地注入通过声学判据。AMI 仍有 3/144 条损伤超过 0.3 dB，均为运动 13、TS3003a.C、峰值 750、延迟 0 至 2。未用 AMI 调参。该轮未改变降噪增益规则，不能据此解除声学限制。

两种正向方案均执行主机 ASan/UBSan 合成及校准负例，另检查了单开共享表、正向加宽缺少压缩、正向加宽同时打开差分覆盖三种非法配置，均被拒绝。主机标准和单麦各在 MDF、NLMS 上通过 65 和 61 项，共 252 项。

按[上批说明](FE_F10_22_RESULTS.zh-CN.md)使用 Release、严格警告和 EMA 构建两个后端，目标 f10_spatial 和 f10_calibrate。目录后缀和追加参数如下。负例只需合成输入。下列 22 目录复用原未压缩对照，ARM 仅构建 f10_spatial，前缀 arm 或 san 使用[既有参数](FE_F10_21_RESULTS.zh-CN.md)。

```text
23b   -DF10_PACKED_POWER=ON -DF10_CENTER_POWER=ON -DF10_WIDE_RADIX=ON
23    -DF10_PACKED_POWER=ON -DF10_CENTER_POWER=ON -DF10_WIDE_RADIX=ON -DF10_WIDE_DIFF=ON
23f   -DF10_PACKED_POWER=ON -DF10_CENTER_POWER=ON -DF10_WIDE_FORWARD=ON
23q   -DF10_PACKED_POWER=ON -DF10_CENTER_POWER=ON -DF10_WIDE_FORWARD=ON -DF10_QUARTER_TABLE=ON
```

```sh
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdf23 /tmp/ap6-nlms23 --trial
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdf23b /tmp/ap6-nlms23b --trial --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdf23f /tmp/ap6-nlms23f --trial --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdf23q /tmp/ap6-nlms23q --trial --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdfsan23f /tmp/ap6-nlmssan23f --trial
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdfsan23q /tmp/ap6-nlmssan23q --trial
rtk proxy python3 -B tests/research/f10_reference/spatial_pressure.py /tmp/ap6-mdf22 /tmp/ap6-nlms22 /tmp/ap6-mdf23q /tmp/ap6-nlms23q
rtk proxy python3 -B tests/research/f10_reference/spatial_pressure.py /tmp/ap6-mdf22 /tmp/ap6-nlms22 /tmp/ap6-mdf23f /tmp/ap6-nlms23f
```

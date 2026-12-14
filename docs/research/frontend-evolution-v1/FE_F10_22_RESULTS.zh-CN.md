# 第二十二批静止校准与正向 FFT 末级精度

[初始合同](FE_F10_22_PLAN.zh-CN.md) · [反向压力](FE_F10_22_OFFSET.zh-CN.md) · [末级精度](FE_F10_22_RADIX.zh-CN.md) · [数据及源码摘要](FE_F10_22.results.json)

同源校准修复了上批的静止等幅反例，但第二麦从 32766 增至 32767 时仍超出 0.1 样点。两种改动均保留在研究目录中，默认配置不变。

## 误差分离

第一麦峰值 128，第二麦反相峰值 32767。仅将 Python 校准转为 float32，最大输出差 0.004887。第 80 频点静止功率约 5.61×10¹²，校准舍入差为 +217242，C 观测相对原 Python 值差为 −831334。该频点残差为负，会被截断到零，单个频点不能解释最终全部误差。离线用相同 C 变换产生 101 帧未压缩历史，对 20 至 67 频点取均值，其余处理带取中位数。只向 C 输入这套校准，Python 仍用原始独立计算结果。仅替换校准后最大差从 0.145540 降至 0.000732，支持观测与校准不一致是主要因素之一。真实试验仍使用独立静止录音，未借用运动输入。

| 版本 | 常规 177 项最大差 | 4 长流最大差 | 8 条边界最大差 | 最大指标差 dB |
|---|---:|---:|---:|---:|
| 32 位同源 | 0.005782 | 0.006042 | 0.108789 | 5.48×10⁻⁷ |
| 中心化同源 | 0.053365 | 0.054466 | 0.108789 | 2.79×10⁻⁶ |
| 中心化同源加末级双精度 | 0.052389 | 0.055665 | 0.103043 | 2.60×10⁻⁶ |

表中误差向上取整。每臂 7/8 条边界达标。第一麦 1024，第二麦从 32767 降至 32766 时，原误差 0.032378 在同源后增至 0.044035。反向变化时原误差 0.207524，同源后 0.108788，末级双精度后 0.103042。不得以显示精度或平均数放行。压力脚本的 margin 使用原校准，表中仅取其零校准长流 rows，8 条边界取各 trial 的 after。未传 AMI 的消毒运行只验证合成及接口，numerical 为 null。

四个运动窗口及 24 条本地注入保持原判定。144 条 AMI 注入仍有 3 项低于 −0.3 dB，均为第 13 条运动 TS3003a.C 峰值 750，延迟 0、1、2。校准变化没有解决弱语音损伤。原始比较器路径重跑与上批完全一致。两种同源臂复跑原六项和 177 项一致，新增两项单独复测一致。末级双精度臂完整复跑一致。

## 资源与回归

离线校准程序独立构建。原在线程序与上批同后端同模式的主机可执行文件哈希一致。末级双精度臂 ARM 两后端 spatial.c.o 同哈希，text 3908 B，比原中心化增加 80 B，状态 51592 B，process 静态栈 208 B。未测真机耗时。ASan/UBSan 覆盖原存储与末级双精度的合成、非法值、短读和多余字节。标准和单麦分别在 MDF、NLMS 通过 65、61 项，共 252 项。

## 复现

沿用[上批配置和数据角色](FE_F10_21_RESULTS.zh-CN.md)，构建目标同时指定 f10_spatial f10_calibrate，ARM 仅需前者。两后端后缀 22 使用原存储，22c 开启 PACKED 和 CENTER，22w 在 22c 上追加 `-DF10_WIDE_RADIX=ON`，san22、san22w 和 arm22w 使用上批对应编译参数。校准程序从标准输入读取精确一秒 16 kHz 交错双麦原生 float32，输出 130 × 101 原生 float32，按频点排列，限主机离线使用。

```sh
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdf22 /tmp/ap6-nlms22
rtk proxy python3 -B tests/research/f10_reference/spatial_compare.py /tmp/ap6-mdf22 /tmp/ap6-nlms22 --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdf22 /tmp/ap6-nlms22 --trial --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdf22c /tmp/ap6-nlms22c --trial --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdf22w /tmp/ap6-nlms22w --trial --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/spatial_pressure.py /tmp/ap6-mdf22 /tmp/ap6-nlms22 /tmp/ap6-mdf22c /tmp/ap6-nlms22c
rtk proxy python3 -B tests/research/f10_reference/spatial_pressure.py /tmp/ap6-mdf22 /tmp/ap6-nlms22 /tmp/ap6-mdf22w /tmp/ap6-nlms22w
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdfsan22 /tmp/ap6-nlmssan22 --trial
rtk proxy python3 -B tests/research/f10_reference/spatial_calibrate.py /tmp/ap6-mdfsan22w /tmp/ap6-nlmssan22w --trial
```

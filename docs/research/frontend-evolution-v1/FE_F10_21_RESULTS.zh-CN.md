# 第二十一批双麦历史压缩与静止功率边界

[原合同](FE_F10_21_PLAN.zh-CN.md) · [边界复核](FE_F10_21_MARGIN.zh-CN.md) · [中心化候选](FE_F10_21_CENTER.zh-CN.md) · [输入、结果和 ARM 身份](FE_F10_21.results.json)

两个候选均减小了状态内存，均未通过附加静止扣除压力检查。保留第二十批默认存储，显式编译开关仅供隔离实验。本轮未改变正式库或消除声学反例。

## 结果

用固定数据运行双后端对照。每个候选的 177 项包括 5 个合成长流、4 个运动窗口、24 个本地注入和 144 个 AMI 注入。最大样点差以 PCM16 样点单位表示。各臂分别与 Python 参考比较。

| 版本 | 177 项最大样点差 | 最大指标差 dB | 2048 步压力最大差 | 校准边界最大差 |
|---|---:|---:|---:|---:|
| 原 32 位 | 0.005782 | 5.82×10⁻⁷ | 0.006042 | 0.145540 |
| 24 位非负功率 | 0.023272 | 1.29×10⁻⁶ | 0.032960 | 22.396973 |
| 24 位相对校准值 | 0.053365 | 2.63×10⁻⁶ | 0.054466 | 0.145540 |

前两类对照均满足 0.1 样点和 0.001 dB 原容差。联合复核确认第十五批外部参考缺口仍只有 100/1000 ms 通过，第十九批频峰保护在 AMI 中仅 6 组触发。第二十批双麦外部损伤的 3 条反例（第 13 条运动、TS3003a.C、峰值 750、时差 0/1/2）在两个压缩候选中保持失败。

## 边界反例

当第一麦峰值为 128，第二麦为反相 32767，输入与静止校准均为同一 4 kHz 纯音时，直接压缩历史使差分功率与校准相减后的误差放大。中心化把量化位置移到扣除校准之后。实数域对固定常量的平移不改变均值和中位数的次序，历史中的负差保持到统计结束。该变化在峰值 1024 时将误差从 3.494385 降至 0.040059，在峰值 32767 时从 0.103516 降至 0.028549。峰值 128 仍超过原门槛，且未压缩对照也失败。不能将剩余差异全部归因于存储。下一步应拆开双麦打包 FFT、功率计算与静止校准转换误差，保持这些输入作为回归。

## ARM 静态资源

| 版本 | 每流状态 B | spatial.c.o text B | process 静态栈 B |
|---|---:|---:|---:|
| 原 32 位 | 64720 | 2688 | 184 |
| 非负压缩 | 51592 | 3764 | 208 |
| 中心化压缩 | 51592 | 3828 | 208 |

130 × 101 个历史值各占 3 字节。两种布局每流均节省 13128 B（20.28%），距离 64 KiB 还有 13944 B。初版通用解码循环使关闭开关时的 text 从上批 2704 B 增至 2888 B，静态栈从 184 B 增至 200 B。恢复原批量复制后得到表中数据，默认输出复测与上批一致。各模式下 MDF 和 NLMS 的空间处理对象分别同哈希。该对象 data 和 bss 均为零，状态由调用方提供。栈数据不含被调函数，交叉编译未测真机实时率、峰值内存与功耗。

## 验证和复现

两臂复跑常规比较和压力比较的 JSON 均一致。两种压缩在双后端通过 ASan/UBSan 合成检查，包括交错流、复位、舍入及负例。仅开中心化的无效配置被 CMake 拒绝。主机标准和单麦两种配置在 MDF、NLMS 上分别通过 65、61 项，共 252 项。保留原 AMI 本地输入权限与角色，缺失时不可声称复现 144 项。

```sh
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf21 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=MDF -DF10_PACKED_POWER=ON
rtk cmake --build /tmp/ap6-mdf21 --target f10_spatial --parallel 4
```

对 MDF、NLMS 各自重复配置，目录前缀分别为 /tmp/ap6-mdf 和 /tmp/ap6-nlms。后缀 base21 关闭两开关，21 如上，21c 追加 `-DF10_CENTER_POWER=ON`。后缀前加 arm 交叉编译，或加 san 做主机消毒检查，分别追加以下一行参数。

```text
-DCMAKE_C_COMPILER=/opt/gcc-linaro-6.3.1-2017.02-x86_64_arm-linux-gnueabihf/bin/arm-linux-gnueabihf-gcc -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=arm '-DCMAKE_C_FLAGS=-mcpu=cortex-a7 -mfpu=neon-vfpv4 -fstack-usage'
'-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie' '-DCMAKE_EXE_LINKER_FLAGS=-no-pie'
```

```sh
rtk proxy python3 -B tests/research/f10_reference/spatial_compare.py /tmp/ap6-mdfbase21 /tmp/ap6-nlmsbase21 --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/spatial_compare.py /tmp/ap6-mdf21 /tmp/ap6-nlms21 --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/spatial_compare.py /tmp/ap6-mdf21c /tmp/ap6-nlms21c --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/spatial_pressure.py /tmp/ap6-mdfbase21 /tmp/ap6-nlmsbase21 /tmp/ap6-mdf21 /tmp/ap6-nlms21
rtk proxy python3 -B tests/research/f10_reference/spatial_pressure.py /tmp/ap6-mdfbase21 /tmp/ap6-nlmsbase21 /tmp/ap6-mdf21c /tmp/ap6-nlms21c
rtk proxy python3 -B tests/research/f10_reference/spatial_compare.py /tmp/ap6-mdfsan21 /tmp/ap6-nlmssan21
rtk proxy python3 -B tests/research/f10_reference/spatial_compare.py /tmp/ap6-mdfsan21c /tmp/ap6-nlmssan21c
```

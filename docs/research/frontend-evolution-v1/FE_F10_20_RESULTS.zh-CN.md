# 第二十批 ONLINE-20 固定内存双麦分频估计

[移植合同](FE_F10_20_PLAN.zh-CN.md) · [逐例结果和交叉编译身份](FE_F10_20.results.json) · [第十九批算法与原反例](FE_F10_19_RESULTS.zh-CN.md)

## 判定

177 个数值对照全部满足预定容差，完整复跑一致。最大样点绝对差 0.005782 个 PCM16 单位，最大衰减或 Δ SI-SDR 差 5.82×10⁻⁷ dB。MDF 和 NLMS 构建的独立双麦探针输出逐字节一致。两种构建均未将本模块接入 AEC 处理链。

| 输入 | 数量 | 结果 |
|---|---:|---|
| 静音、冲激、独立、同相、反相长流 | 5 | 数值符合，活动切换、跨环回绕、前缀和旁路通过 |
| 两档运动、各两窗 | 4 | 中高频八项均达到 3 dB |
| 本地注入 | 24 | Δ SI-SDR 均达到 −0.3 dB |
| AMI 外部语音注入 | 144 | 141 达标，3 条原反例仍失败 |

第 5 条原窗中频 3.027192 dB，第 13 条 5.394344 dB。第 13 条叠加 TS3003a.C、峰值 750、时差 0/1/2 样点后 Δ SI-SDR 分别为 −0.457252、−0.457655、−0.457680 dB。原失败未翻转，数值通过不构成算法放行。外部音频按第十九批来源和许可仅用于核对，未导出。

## 实现和状态

[研究头文件](../../../tests/research/f10_reference/spatial.h)与[C 实现](../../../tests/research/f10_reference/spatial.c)仅在研究 CMake 中显式构建。调用者持有独立状态。初始化传入 161 个静止背景频点功率，有效区间为第 20 至 149 点。每步输入 160 对双麦交错浮点样点，标度为 PCM16，输出前一步第一麦处理结果。起始丢弃第一个输出，末尾以零帧和该步活动标志排空。输入输出缓冲分离。无效数值和非法标志在更新状态前拒绝。失效时重置历史长度和位置，上一合成尾部排空后严格旁路。重新初始化可清除完整工作区。

以两路信号打包复数，320 点变换按 5×64 分解，复用原 ap_fft 的 64 点实现。中频 48 个频点使用双精度滑动和，每次环形回绕时重算。高频 82 个频点用固定工作区堆选择中位数。仅对增益减 1 的频谱作逆变换，再叠加原信号。轮速时钟对齐和静止校准仍在主机 Python 中处理。堆选择的端侧周期、实时调度与整链负载尚未测量。

## 资源证据

两种 Cortex-A7 交叉构建的 spatial.c.o 哈希一致。GNU size 显示 text 2704、data 0、bss 0 字节。对象依赖 ap_fft、数学和内存操作，其代码不计入 2704 字节。单实例由调用者提供，交叉 nm 的 stream 长度为 0xfcd0，即 64720 字节，低于本批研究上限 65536 字节，仅余 816 字节。101×130 个历史浮点数占 52520 字节。编译器静态栈初始化 64 字节、处理函数 184 字节，未包含被调函数或调用方。测试程序同时持有三个实例用于交错验证。无实际 ARM 设备耗时、整链内存或功耗结论。

## 复现

使用第十九批的本地录音、静止标定和 AMI 文件。

```sh
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf20 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=MDF
rtk cmake --build /tmp/ap6-mdf20 --target f10_spatial --parallel 4
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms20 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=NLMS
rtk cmake --build /tmp/ap6-nlms20 --target f10_spatial --parallel 4
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdfarm20 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=MDF -DCMAKE_C_COMPILER=/opt/gcc-linaro-6.3.1-2017.02-x86_64_arm-linux-gnueabihf/bin/arm-linux-gnueabihf-gcc -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=arm '-DCMAKE_C_FLAGS=-mcpu=cortex-a7 -mfpu=neon-vfpv4 -fstack-usage'
rtk cmake --build /tmp/ap6-mdfarm20 --target f10_spatial --parallel 4
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlmsarm20 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=NLMS -DCMAKE_C_COMPILER=/opt/gcc-linaro-6.3.1-2017.02-x86_64_arm-linux-gnueabihf/bin/arm-linux-gnueabihf-gcc -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=arm '-DCMAKE_C_FLAGS=-mcpu=cortex-a7 -mfpu=neon-vfpv4 -fstack-usage'
rtk cmake --build /tmp/ap6-nlmsarm20 --target f10_spatial --parallel 4
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdfsan20 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=MDF '-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie' '-DCMAKE_EXE_LINKER_FLAGS=-no-pie'
rtk cmake --build /tmp/ap6-mdfsan20 --target f10_spatial --parallel 4
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlmssan20 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=NLMS '-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie' '-DCMAKE_EXE_LINKER_FLAGS=-no-pie'
rtk cmake --build /tmp/ap6-nlmssan20 --target f10_spatial --parallel 4
rtk proxy python3 -B tests/research/f10_reference/spatial_compare.py /tmp/ap6-mdf20 /tmp/ap6-nlms20 --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/spatial_compare.py /tmp/ap6-mdfsan20 /tmp/ap6-nlmssan20
```

ASan/UBSan 覆盖五个合成长流、双实例交错、状态重置、非法校准、截断、非有限输入和错误标志。完整录音对照使用普通 Release 构建。主机常规 MDF/NLMS 重建后各 65/65，单麦各 61/61。

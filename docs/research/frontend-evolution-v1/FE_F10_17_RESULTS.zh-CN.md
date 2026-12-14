# 第十七批噪声底控制与残差周期变化

[噪声底实验合同](FE_F10_17_PLAN.zh-CN.md) · [周期变化合同](FE_F10_17_PITCH.zh-CN.md) · [逐例结果和交叉编译身份](FE_F10_17.results.json)

基线为第十六批工作树。两项实验分别完整复测，两次 JSON 内容一致。未改正式流水线、VAD 或 NS。三种噪声底控制和一项局部保护均未通过全部原条件。

## 噪声底更新

每臂固定 64 组扫频与 16 组无语音合成反例，使用同一批 16 kHz 合成 PCM，分别维护状态。不同后端与配置共享录音。未插桩增益前流水线的 PCM 和指标逐字节匹配，核对了第十五批 64 组输入和输出哈希。逐帧比较原 VAD 及重命名副本，检查首次噪声底变化不能提前改变当帧判定。

| 阻止上升的条件 | 弱声达标 / 32 | 常规达标 / 32 | 突升无退化 / 8 | 纯音无退化 / 8 |
|---|---:|---:|---:|---:|
| S 慢更新 | 0 | 2 | 0 | 0 |
| F 快更新 | 0 | 0 | 0 | 0 |
| H 保持期间低峰均比的慢更新 | 8 | 32 | 8 | 2 |

S 在 24 组弱声中增加命中，但纯音新增 67 至 185 帧误报。F 的全部弱声召回为 1，却把每条无语音输入的 800 帧中的 779 帧判为活动，末秒全部误报。原臂末秒均无误报。快更新对解除持续误判有实际作用。

H 使 18 组弱声的召回提高，最多净增 13 帧，全部 64 组扫频的误报数不变。然而 6 组纯音额外误报 1 至 5 帧，未达到零退化。不能只用延长保持来解决弱声漏检。

## 局部周期变化

固定 AEC 后输入，实测新增触发只作用于噪声估计，未改实际双讲标志。复核 FREEZE-06、JOINT-10 和改变第 250 帧后输入的前缀一致性。

| 后端与配置 | 弱声首次新增触发帧（从 0 开始） | 后 200 帧新增触发 | 弱声后段投影增量 | 纯音后段功率退化 dB |
|---|---:|---:|---:|---:|
| MDF CALL | 356 | 14 | 0.001051 | 0.547 |
| MDF ASSISTANT | 391 | 6 | 0.000178 | 1.105 |
| NLMS CALL | 210 | 41 | 0.058911 | 3.715 |
| NLMS ASSISTANT | 275 | 40 | 0.041574 | 3.675 |

正常双讲、回声与路径突变通过局部指标。NLMS 两个弱声条件通过，MDF 两个弱声条件没有达到 0.03。纯音也产生 13 至 23 次新增触发，四组均超过 0.3 dB。下一步需要在开发数据上分开检查有限帧长的相位敏感性和 AEC 残差的扰动，避免直接放宽门槛。

## ARM 资源与复现

Linaro GCC 6.3.1，Cortex-A7、NEON VFPv4、Release、-O3。两个后端的重命名 VAD 对象一致。GNU size 的 text 分别为原版 708、S 720、F 720、H 740 字节，data 和 bss 均为 0。四个处理函数的编译器静态栈均为 40 字节，不含被调函数。用符号大小测得每实例状态 8 字节。以上只覆盖 VAD 对象，未测整链栈峰值、周期保护开销、设备耗时或功耗。初次构建因对象目标缺生成头搜索路径失败，改用 audio_pipeline 的实际 include 路径后重新构建通过。

```sh
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf17 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=MDF -DF10_PRE_GAIN=ON -DF10_FLOOR=ON
rtk cmake --build /tmp/ap6-mdf17 --target f10_pre f10_floor f10_fixed f10_replay --parallel 4
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms17 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=NLMS -DF10_PRE_GAIN=ON -DF10_FLOOR=ON
rtk cmake --build /tmp/ap6-nlms17 --target f10_pre f10_floor f10_fixed f10_replay --parallel 4
rtk proxy python3 -B tests/research/f10_reference/floor_eval.py /tmp/ap6-mdf17 /tmp/ap6-nlms17
rtk proxy python3 -B tests/research/f10_reference/period.py /tmp/ap6-mdf17 /tmp/ap6-nlms17
rtk proxy python3 -B tests/research/f10_reference/test_floor.py
```

交叉构建将目录名换为 mdfarm17、nlmsarm17，保留上述配置并加以下选项，目标取 f10_pre 和 f10_floor。

```text
-DCMAKE_C_COMPILER=/opt/gcc-linaro-6.3.1-2017.02-x86_64_arm-linux-gnueabihf/bin/arm-linux-gnueabihf-gcc -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=arm '-DCMAKE_C_FLAGS=-mcpu=cortex-a7 -mfpu=neon-vfpv4'
```

用交叉工具链 size 读取 CMakeFiles/floor_*.dir/*.o，检查同目录 .su 文件，nm -S 对照 f10_floor 中 f10_state_size 的大小。主机 MDF/NLMS 重建后常规各 65/65、单麦各 61/61。研究测试 test_floor、test_diagnostics16、test_meeting 共 13/13。

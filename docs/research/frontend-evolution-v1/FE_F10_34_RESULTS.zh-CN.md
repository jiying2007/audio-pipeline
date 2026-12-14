# 第三十四批双麦相位约束

[实验预注册](FE_F10_34_PLAN.zh-CN.md) · [ARM 预注册](FE_F10_34_ARM.zh-CN.md) · [视图与对象身份](FE_F10_34.results.json)

假定保护目标等时到达两麦，在第三十三批触发时，按第一路峰位置读取第二路复谱。主相角绝对值不超过半个样点对应相位才允许保护。两路各运行一套单麦 AEC，第二路仅作为判据，第一路原始输出不混入第二路。两路共享同一合成回声和播放参考，增加的扫频可提前或推迟。该假设未在实际阵列上验证。

| 场景 | 达标 | 观测 |
|---|---:|---|
| 原五场景，两路相同 | 20/20 | 复现第三十三批原输出及噪声状态 |
| 扫频干扰，±1 或 ±2 样点 | 16/16 | 无限幅，两窗输出功率变化为零 |
| 扫频干扰，零时差 | 0/4 | 晚段功率仍增加 2.725 至 3.474 dB |
| 弱目标，±1 或 ±2 样点 | 0/16 | 无限幅，晚段投影增量均为零，低于 0.03 |

总计 36/56。方向限制同时排除了侧向弱目标，单凭到达方向仍然无法辨别来源。零时差干扰与原普通双讲同波形同观测，保留冲突。不得依据本实验假定用户始终位于正前方。未测自然声场或声道失配。

## 资源与回归

两个后端的 Cortex-A7 交叉构建对象显示相同数值。单位字节。包含测试程序及其静态历史，未计入第二套 AEC、外部函数、运行时数据和完整调用栈。

| replay.c.o | text | bss | replay_ns_process 静态栈 |
|---|---:|---:|---:|
| 原回放 | 4573 | 3600 | 168 |
| 移动峰 | 5033 | 3688 | 168 |
| 相位约束 | 5597 | 4328 | 4912 |

相位判据增加 4744 字节函数栈和 640 字节静态存储。未实测 ARM 耗时。主机两轮 Release 与 ASan/UBSan 一轮结果相同。两路分别改写第 250 帧以后的输入均不影响前 250 帧。截断和非有限第二路均被拒绝。标准和单麦双后端分别通过 65、65、61、61 项。

## 复现

先构建[第三十三批](FE_F10_33_RESULTS.zh-CN.md)。下列命令将 MDF、mdf34 替换为 NLMS、nlms34 再构建另一端。消毒器沿用第三十三批设置。ARM 目录编号前加 arm，追加下列交叉配置，构建 f10_replay、f10_peak、f10_phase，检查对应 replay.c.o 和 replay.c.su。

```sh
rtk cmake -S tests/research/f10_reference/phase -B /tmp/ap6-mdf34 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_NS_ESTIMATOR=EMA
rtk cmake --build /tmp/ap6-mdf34 --target f10_phase --parallel 4
rtk proxy python3 -B tests/research/f10_reference/phase_analysis.py /tmp/ap6-mdf33 /tmp/ap6-nlms33 /tmp/ap6-mdf34 /tmp/ap6-nlms34
# -DCMAKE_C_COMPILER=/opt/gcc-linaro-6.3.1-2017.02-x86_64_arm-linux-gnueabihf/bin/arm-linux-gnueabihf-gcc -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=arm '-DCMAKE_C_FLAGS=-mcpu=cortex-a7 -mfpu=neon-vfpv4 -fstack-usage'
```

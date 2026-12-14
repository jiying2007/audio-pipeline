# 第十八批弱声保护与纯音误触发

[拆解及平滑合同](FE_F10_18_PLAN.zh-CN.md) · [频峰确认及验证合同](FE_F10_18_DRIFT.zh-CN.md) · [资源合同](FE_F10_18_RESOURCE.zh-CN.md) · [完整结果](FE_F10_18.results.json)

频峰确认 M 满足 FREEZE-06 的 20 组局部开发条件，但没有改善第十批公开语音注入。平滑 L 改善了注入指标，却使四组 320 Hz 干扰超限。因此保留两项研究结果，不替换正式算法。局部判定只改变噪声估计的更新时机，不改实际 DTD 标志、RES 或 AEC 权重。

## 逐帧归因

原第十七批门控通过独立重算。理想纯音 5 个频率 × 4 个初相位均未触发，包括 320 Hz。经 HPF、AEC 等前级处理后的 320 Hz 场景额外触发 13 至 23 帧。有限窗与初相位不足以单独复现本组误判，不能由此将全部差异归因于 AEC。弱声后 200 帧的功率均越过检测下限，但 MDF 两种配置分别只有 59、51 帧满足相邻样点连续性条件，NLMS 为 160、164 帧。

## 单变量对照

L 仅给检测支路增加 8 点滑动平均。M 另要求最近两个不重叠的 200 ms 窗口都有集中谱峰且位置移动至少一个 512 点 FFT 频点。M 需要 400 ms 输入历史，不等于给输出增加 400 ms 延时。两个窗口可能横跨信号起点。历史只适用于研究程序单进程单流。

| 后端与配置 | L 弱声投影增量 | L 纯音后段退化 dB | M 弱声投影增量 | M 弱声新增触发帧 | M 纯音退化 dB |
|---|---:|---:|---:|---:|---:|
| MDF CALL | 0.2579 | 0.540 | 0.2458 | 72 | 0 |
| MDF ASSISTANT | 0.2213 | 1.094 | 0.2003 | 71 | 0 |
| NLMS CALL | 0.2123 | 4.135 | 0.1760 | 76 | 0 |
| NLMS ASSISTANT | 0.2188 | 4.362 | 0.1682 | 70 | 0 |

L 通过 16/20，M 通过 20/20。M 的正常、弱声两窗相对误差均不增，弱声后段投影增加超过 0.03，回声、纯音及路径跳变均无新增触发，均未超过 +0.3 dB。核验第六批输入哈希、正常回放逐样点一致、第十批 JOINT 和第十七批周期对照。更改第 250 帧起的未来输入不影响此前结果。两轮候选结果一致。

## 固定候选迁移

240、480 Hz 干扰与下降扫频的 12 组附加合成压力测试，两臂均符合对应门槛。M 对 8 组纯音零新增触发，下降扫频投影增量 0.159 至 0.195。L 对两档纯音仍有触发，输出功率变化未超门槛。

沿用[第十批独立注入合同](FE_F10_10_VALIDATION.zh-CN.md)与 Microsoft P.808 CC BY 4.0，固定 revision 83b5ce8c3c8654a74fbae2d6171e11018636a5a8。核对原 WAV 哈希、Git blob、基准及 JOINT 全部指标，不分发音频。两个 math 片段前缀相关性约 0.99999938，只代表狭窄注入条件，16 组不具备 16 个独立说话人的覆盖。L 的投影增加 0.00434 至 0.02214，相对误差下降 0.00474 至 0.01746。M 的 16 组新增触发全部为零，与 JOINT 输出相同。扫频改善不能证明真实语音改善。验证结果仅作否证，不用于阈值搜索。

## 资源和回归

两个 Cortex-A7 构建的 replay.c.o 哈希一致，GNU size 为 text 4573、data 0、bss 3600 字节。nm 确认 M 的采样历史 1600、频点历史 160、两计数共 8 字节，合计 1768 字节，未计 L 和第十七批已有状态。编译器报告研究 main 静态栈 15304 字节，包含输入输出、NS 状态和频谱临时量，不能当作单独算法的栈增量。未测 ARM 执行耗时。正式运行库无该探针。

NumPy 独立复核全部 20 组 M 门控，16 项截断、非有限、错误标志和尾字节负测通过。两后端主机重建后常规各 65/65，单麦各 61/61。

## 复现

```sh
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf18 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=MDF
rtk cmake --build /tmp/ap6-mdf18 --target f10_fixed f10_replay --parallel 4
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms18 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=NLMS
rtk cmake --build /tmp/ap6-nlms18 --target f10_fixed f10_replay --parallel 4
rtk proxy python3 -B tests/research/f10_reference/period_diagnosis.py /tmp/ap6-mdf18 /tmp/ap6-nlms18
rtk proxy python3 -B tests/research/f10_reference/period.py /tmp/ap6-mdf18 /tmp/ap6-nlms18 --mode period
rtk proxy python3 -B tests/research/f10_reference/period.py /tmp/ap6-mdf18 /tmp/ap6-nlms18 --mode filtered
rtk proxy python3 -B tests/research/f10_reference/period.py /tmp/ap6-mdf18 /tmp/ap6-nlms18 --mode moving
rtk proxy python3 -B tests/research/f10_reference/period_transfer.py /tmp/ap10-p808 /tmp/ap6-mdf18 /tmp/ap6-nlms18
rtk proxy python3 -B tests/research/f10_reference/verify_period.py /tmp/ap6-mdf18 /tmp/ap6-nlms18
```

交叉编译使用 mdfarm18、nlmsarm18 目录，目标 f10_replay，追加以下参数。用交叉 size、nm -S 和 .su 检查 CMakeFiles/f10_replay.dir/replay.c.o 与对应静态栈报告。

```text
-DCMAKE_C_COMPILER=/opt/gcc-linaro-6.3.1-2017.02-x86_64_arm-linux-gnueabihf/bin/arm-linux-gnueabihf-gcc -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=arm '-DCMAKE_C_FLAGS=-mcpu=cortex-a7 -mfpu=neon-vfpv4 -fstack-usage'
```

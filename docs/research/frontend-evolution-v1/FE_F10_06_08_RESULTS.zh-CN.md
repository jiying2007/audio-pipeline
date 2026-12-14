# F10 第六至八批研究结果

2026-12-12。使用本地 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b 及已有工作树。此次没有候选满足全部要求。保留运行库默认值。数据仅来自合成输入和原 F10 开发录音，两个通道分别做单麦实验，不能计作独立录音或双麦联合处理。

[固定输入与更新观测](FE_F10_FIXED_06.zh-CN.md) · [调度对照](FE_F10_CADENCE_07.zh-CN.md) · [扩展条件](FE_F10_GAP_STRESS_08.zh-CN.md) · [第六、七批数据](FE_F10_06_07.results.json) · [第八批数据与文件哈希](FE_F10_08.results.json)

## 暂停更新会影响缺口后的更新频率

缺口中设 far=0，两个后端都没有调用更新函数，系数未变。但稳态计数被重置。恢复首 50 ms，MDF 的更新调用从补零臂的 13 增至 25，NLMS 从 400 增至 800。后 450 ms 分别从 112 增至 222、3600 增至 7120。调用数不代表权重实际变化次数。

在独立探针中仅保留调度器的远端激活输入。实验已知缺口外始终有远端且无双讲。完整和补零对照输出一致，暂停臂恢复前一致，恢复后逐帧更新次数与补零相同。以完整参考输出为目标，恢复 500 ms 内计算 10 log10(暂停臂误差均方 / 补零臂误差均方)。负值表示更接近完整输出，不能解释成 ERLE 或听感改善。

100 ms 缺口、通道 0 的八例中，MDF 超过 +0.3 dB 的例数由 7 降至 3，最差仍为 +0.805 dB。NLMS 由 3 降至 0，八例均改善。固定 NLMS 再扩展到以下条件，两次运行的 80 组结果一致，原八例与第七批差异小于 1e-10 dB。

| 缺口 | 通道 0 范围 dB | 通道 1 范围 dB | 组判定 |
|---|---:|---:|---|
| 10 ms | −2.668 至 +0.448 | −2.796 至 +0.370 | 两组失败 |
| 20 ms | −3.676 至 −0.265 | −3.766 至 −0.245 | 两组满足 |
| 30 ms | −2.648 至 −0.443 | −3.206 至 −0.405 | 两组满足 |
| 100 ms | −16.564 至 −0.860 | −16.565 至 −1.400 | 两组满足 |
| 1000 ms | −16.016 至 −1.773 | −15.469 至 −1.862 | 两组满足 |

10 ms 时第 4 条通道 0 增加 0.388 dB，第 12 条通道 0、1 分别增加 0.448、0.370 dB。第 4 条的偏差主要出现在后 450 ms，第 12 条两路在首 50 ms 增加 0.985、0.930 dB。拒绝整项候选。实际流开始丢帧时还不知道最终缺口长度，不能据此事后选取长缺口策略。下一步需要能标注真实参考停更、静音及双讲的独立输入，先检验可观测性，再决定控制逻辑。

## 弱近端与运动噪声

20 组 EMA 固定输入回放均重现原浮点输出。CALL 合成弱声起音的投影系数在仅关闭起音 RES 时，MDF 从 0.468 升至 0.871，NLMS 从 0.388 升至 0.893。后段投影不变。已知近端出现后冻结噪声估计，后段投影分别从 0.382 升至 0.856、从 0.371 升至 0.804。两项对照使用了已知标签，只用于区分起音和持续衰减。MCRA、按语音概率保护和限频保护在 320 Hz 干扰下均失败，后段输出功率比基线高 5.61 至 9.47 dB。

轮速反馈控制的增益在无活动时通过单位增益检查。第 5、13 条的 1 至 3.4 kHz 背景分别下降 0.804、1.670 dB，3.4 至 7.5 kHz 下降 2.233、2.526 dB。四组注入近端 Δ SI-SDR 为 +0.005 至 +0.012 dB。语音保护满足，四个背景读数均未达到 3 dB。

## 宿主复现

从仓库根目录执行。需要 NumPy，运动和缺口实验还需要 rpm.py 校验的本地开发数据。独立构建目录中的私有探针会核验 AEC 源码哈希。第八批会自动比对第七批记录。所有命令只输出数值或校验结果。

```bash
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mcra -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_NS_ESTIMATOR=MCRA
rtk cmake --build /tmp/ap6-mcra --target f10_replay
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_NS_ESTIMATOR=EMA -DF10_GAP_TRACE=ON
rtk cmake --build /tmp/ap6-mdf --target f10_fixed f10_replay f10_gap f10_trace_state f10_cadence
rtk python3 -B tests/research/f10_reference/freeze.py /tmp/ap6-mdf /tmp/ap6-mcra
rtk python3 -B tests/research/f10_reference/recovery.py /tmp/ap6-mdf
rtk python3 -B tests/research/f10_reference/recovery.py /tmp/ap6-mdf --cadence
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=NLMS -DAP_NS_ESTIMATOR=EMA -DF10_GAP_TRACE=ON
rtk cmake --build /tmp/ap6-nlms --target f10_fixed f10_replay f10_gap f10_trace_state f10_cadence
rtk python3 -B tests/research/f10_reference/freeze.py /tmp/ap6-nlms /tmp/ap6-mcra
rtk python3 -B tests/research/f10_reference/recovery.py /tmp/ap6-nlms
rtk python3 -B tests/research/f10_reference/recovery.py /tmp/ap6-nlms --cadence
rtk python3 -B tests/research/f10_reference/check_probes.py /tmp/ap6-nlms /tmp/ap6-mcra
rtk python3 -B tests/research/f10_reference/motor.py
rtk python3 -B tests/research/f10_reference/stress.py /tmp/ap6-nlms
```

两后端 Release 宿主 CTest 各 65/65。另用 ASan 和 UBSan 检查 NLMS 探针的静音、截断、额外数据、非有限值与合成弱声回放，MCRA 对照使用普通构建。ARM Cortex-A7 交叉编译后用 QEMU 复核第 4、12 条双通道各自的 10 ms 候选，输出最大绝对差为 0，逐帧调用数相同。未执行 SSC305 实机、现场通话、唤醒、资源或长稳测试。

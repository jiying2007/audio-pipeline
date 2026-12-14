# 第十五批 VAD 取样位置与 NLMS 参考缺口

[增益前判定合同](FE_F10_15_PLAN.zh-CN.md) · [能量补偿合同](FE_F10_15_GAP.zh-CN.md) · [迁移合同及溢出记录](FE_F10_15_VALIDATION.zh-CN.md) · [逐例结果和源码身份](FE_F10_15.results.json)

两项候选均留在研究工程。开发和独立评价分开，两套数据不合并。主机定向测试不能替代端侧验收。

## VAD

仅在私有构建中将 VAD 移至 AGC 前，保留 NS 输出和原阈值。正式流水线中双讲标志在此之前生成，不能靠这次调整改变双讲控制。16 条合成序列分别用两个后端、两种配置，64 个对照各有三臂，重复一次，结果一致。所有候选的输出 PCM 等同原链，音量、削波因此不变，活动概率与判定逐帧等同关闭 AGC 的对照。64 组误报减少 9 至 35 帧，48 组召回改善，16 组不变。

| 峰值 | 种子 151 达标 | 种子 152 达标 |
|---|---:|---:|
| 750 | 4/16 | 4/16 |
| 3000 | 16/16 | 16/16 |

24 组弱声失败集中在高噪、噪声升高与噪声降低三类。召回仅 0.0925 至 0.3825。种子 151 的 MDF CALL 恒定高噪，峰值 3000 时 F1 从 0.145 升至 0.948，750 时从 0.051 升至 0.214。增益顺序只能解释部分损伤。下一步应独立观测 NS 前后局部能量、噪声估计与上游概率，区分降噪损伤和 VAD 自适应失配。合成扫频不足以证明真实语音改善。

## NLMS 缺失能量补偿

80 个开发视图的恢复总窗相对补零偏离均减少，61 个优于第十一批平方加权，20 个优于原暂停臂。单帧两通道最佳值分别为 −1.210、−1.128 dB，最差仅 −0.025、−0.018 dB。10/10 组通过，完整复测一致。仅适用于每进程单流、单次已知丢失，未建立真实流缺口标识和多实例生命周期。下面用独立语料检验固定候选。

[Microsoft AEC Challenge 固定源和许可](https://github.com/microsoft/AEC-Challenge/blob/6c633d0a9d2a143a0e364899b91b06f127315b18/README.md#dataset-licenses) 14 条 WAV 按仓库锁核验。初版重采样溢出拒绝。下表仅为 EV2 统一半幅输入。每格为恢复后 500 ms 相对补零的偏差功率比 dB，以完整参考臂为目标，负值更好。JSON 沿用 stress.deviation 的 pause 字段表示传入的比较臂误差，external 下 candidate.pause 为候选误差。无效表示零分母或零分子，不代填零。

| 场景 | 10 ms | 20 ms | 30 ms | 100 ms | 1000 ms |
|---|---:|---:|---:|---:|---:|
| aec-farend-static-00113069 | -0.003 | 0.071 | 0.376 | -3.255 | -2.105 |
| aec-farend-static-02462e78 | 0.004 | 0.009 | -0.006 | 0.026 | -0.020 |
| aec-farend-moving-00dppl | -0.100 | -0.021 | -0.126 | -0.335 | 0.068 |
| aec-farend-moving-01866103 | -0.001 | -0.010 | 0.071 | -0.014 | 0.208 |
| aec-nearend-static-07psr2 | 0.078 | 0.192 | -0.386 | 0.047 | -0.047 |
| aec-doubletalk-static-00113069 | 无效 | 无效 | 无效 | 无效 | 无效 |
| aec-doubletalk-moving-00dppl | 无效 | 无效 | 无效 | 无效 | 0.000 |

四条纯远端按缺口长度仅 2/5 组通过。10、20 ms 均未达到至少一例 −1 dB，30 ms 还出现 +0.376 dB 越界。初版分组漏选 movement 后缀，错误地判定五组全失败。修正后强制每组四条，完整重跑 35 条原始数值一致。双讲固定缺口参考功率不高于 5.8×10⁻¹³，9 条比值无效，余下一条接近零变化。不能据此评价双讲保护。无干净近端真值，不将偏离解释为 ERLE 或听感。保持验证隔离，不根据此表选择时长分支。

## 复现

使用[第八批开发数据](FE_F10_08.results.json)及[第九批 hosted 构建步骤](FE_F10_09_RESULTS.zh-CN.md)。研究目录 CMake Release，AP_STRICT_WARNINGS=ON，AP_NS_ESTIMATOR=EMA。

```sh
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf15 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=MDF -DF10_PRE_GAIN=ON
rtk cmake --build /tmp/ap6-mdf15 --target f10_post f10_pre f10_meeting --parallel 4
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms15 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=NLMS -DF10_PRE_GAIN=ON
rtk cmake --build /tmp/ap6-nlms15 --target f10_post f10_pre f10_meeting --parallel 4
rtk proxy python3 -B tests/research/f10_reference/pre_gain.py /tmp/ap6-mdf15 /tmp/ap6-nlms15
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms15e -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=NLMS -DF10_GAP_TRACE=ON
rtk cmake --build /tmp/ap6-nlms15e --target f10_cadence f10_energy f10_paired --parallel 4
rtk proxy python3 -B tests/research/f10_reference/history.py /tmp/ap6-nlms15e --variant energy
rtk proxy python3 -B tests/research/f10_reference/gap_external.py /tmp/ap6-nlms15e /tmp/ap9-corpus --headroom
```

空流、短帧、尾部残字节和互换后端目录按预期拒绝。会议代理指标单测 5/5。主机常规 MDF、NLMS 重建后各 65/65，单麦各 61/61。无 ARM 实机数据。

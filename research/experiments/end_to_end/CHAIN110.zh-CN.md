# FE-CHAIN-110 持续运动回声和实时响应

[基线](CHAIN109.zh-CN.md) · [冻结方案、输入代码与逐项结果](chain110.json) · [数据许可和 CPU 分母](README.zh-CN.md)

本轮采用 Z109 加可选 ACOUSTIC_FAST_TRACK。ARM 另测已有的 ACOUSTIC_HALF。所有研究开关均沿用关闭的默认值。没有独立语音替代结论。

## 按变量复测

保持旧的冻结、回声缺口和双讲保护。沿用 RECENT，持续失配计数饱和且归一化功率谱峰值低于均值六倍时，仅加快当前帧更新。历史回放仍受限制。普通步长保持 1.5。

|运动开发输入|Z109|M1 步长 1.75|M2 步长 2.0|
|---|---:|---:|---:|
|10501|6.538|6.946|7.253|
|10502|9.711|10.408|10.903|

数值为双通道回声衰减 dB。两组弱近端投影保持 0.941、0.963。选择 M2 后，ARM 仿真持续运动后半段从 8.499 提高到 9.622 dB，静止、阶跃恢复和弱近端投影保持 71.69 dB、68.41 dB、0.995。原缺口方向 9 项、追加 8 项和训练录音 40 段维持通过。同增益同时差仍无法分离。

另用种子 24101 至 24112 做冻结后的合成诊断。宽带六组平均增加 0.733 dB。带色六组两升三平，24108 下降 0.0113 dB，保留此反例。叠加弱声后配对投影范围约 0.992 至 1.013。未使用这些结果调参。步长 2.0 对其他谱形的稳定性仍需验证，不能据此普遍提高自适应步长。

## 弱起声负结果

只使用四名训练说话人索引 5 的 160 个窗口。在强保护条件后追加短时释放，取原剩余保护长度与试验长度的较大值。B1 以前帧提示和当前分数大于 −1.5 触发 3 跳，B2 用单帧大于 −0.5 触发 2 跳，B3 用大于 −1 触发 1 跳。三者均为 136/160，B1 第 45 号新增 SI-SDR 失败。全部撤回。最终两种模式与 Z109 输出摘要相同，仍有 24 窗口失败，其中起声 20、整体增益 11、SI-SDR 2，类别重叠。证据中 gain 为起声前五个分析窗口的输出投影。下一步应检查背景与弱声混合后的频带证据。

## ARMv7 实机合成短测

每程序 nice 19、30 秒上限、160 跳。按模式交替对照，第二轮反向，未锁频或锁定系统负载。连续回放各模式 CPU 秒取两轮平均。定时回放另计每轮末 115 跳。

|配置|基础 CPU 秒|空间 CPU 秒|线程最大 ms|响应超期|响应最大 ms|
|---|---:|---:|---:|---:|---:|
|A109arm|0.50561|0.49518|本轮未测|本轮未测|本轮未测|
|A110arm|0.49342|0.50349|5.407|29/460|44.22|
|H110arm|0.47699|0.48060|4.846|32/460|57.27|

H110arm 在约束梯度变换中跳过已知为零或将丢弃的半块。相对 A110arm，CPU 降低 3.33% 和 4.55%。相对历史分母分别为 23.30 和 22.97 倍。连续回放和定时回放校验值均为 3553831057。该基准未模拟运动输入。仅保留为计算优化选项，响应超期未改善。

FE-TIMING-110 单独复建 D110arm，沿用 H110arm 算法，计时结束后分类。计划释放至完成减去处理墙钟时间得到启动延迟，包含前帧积压。超过 16 ms 的响应依次归入线程计算超期、启动已到截止点、处理墙钟超期、两段叠加超期，四类互斥。本次分别为 0、0、15、6，共 21/460。线程最长 4.56 ms，启动延迟最长 15.58 ms。不能从这些数据推定抢占原因、责任线程或应用优先级下的表现。设备临时文件已逐一按摘要核验并回收。

## 复现与验收

按上轮构建流程使用 JSON 中的 host_flags，交叉构建另用 arm_extra，H 和 D 增加 half_extra。早期计时源为上一轮版本，当前版本包含分类输出。补测代码 supplement.probe 的两个参数依次为 Z109 和 Z110 的 echo_run。输入为合成数据，结果依次为衰减和配对投影。

```sh
rtk proxy cmake -S research/acoustic_lab -B build/acoustic/chain110/Z110 -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON -DACOUSTIC_PROJECT=ON -DACOUSTIC_HOLD=ON -DACOUSTIC_RELOCK=ON -DACOUSTIC_ONSET=ON -DACOUSTIC_GAP_PAIR=ON -DACOUSTIC_BAND_TRACK=ON -DACOUSTIC_GAP_LEVEL=ON -DACOUSTIC_GAP_NEAR=ON -DACOUSTIC_RECENT=ON -DACOUSTIC_GAP_ANGLE=ON -DACOUSTIC_GAP_TRACK=ON -DACOUSTIC_GAP_REFRESH=ON -DACOUSTIC_EVIDENCE=ON -DACOUSTIC_FAST_TRACK=ON
rtk proxy cmake --build build/acoustic/chain110/Z110 -j 5
rtk proxy cmake -E chdir build/acoustic/chain110/Z110 ctest --output-on-failure
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.gap_motion build/acoustic/chain110/Z110 --transfer
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.tracking_stress build/acoustic/chain110/Z110
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/acoustic/chain110/Z110 "$FSDD"
```

起声检查如实返回 1。主机、ASan/UBSan、ARM 仿真各配置均 8/8。两模式合成对照各 18 项通过，主机扩展各 35 项通过。仿真与主机 8 项 PCM 最大偏差 1。MDF 和 NLMS 各 66/66，三个固定研究配置各 10/10。缺少 RECENT 与 STEP_UP 的配置被拒绝。

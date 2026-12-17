# FE-CHAIN-103 双讲保护与路径切换

**P11 保留为研究候选。** [前轮 V](CHAIN102.zh-CN.md) · [冻结输入、假设、源码摘要、全部筛选、失败项、设备数据](chain103.json) · [原百倍口径](../throughput/HUNDRED_PROTOCOL.zh-CN.md)

基于 34dd988d 加本地 102 V。双麦同步参考，16 kHz，每跳 256 点，整链延迟 512 点。主机两个模式各自按原门槛对比，不合并计数。外部 A 使用此前核验的冻结 ARM 回放，逐项核对输入摘要，未重新确认现场版本。

|开发指标|V|P3|P11|
|---|---:|---:|---:|
|外部合成对照|18/18|18/18|18/18|
|内部扩展|29/35|33/35|35/35|
|双讲 SI-SDR，484 / 485，dB|15.13 / 14.69|49.18 / 47.24|49.18 / 47.24|
|弱声 SI-SDR，484 / 485，dB|32.07 / 12.66|49.73 / 48.03|49.73 / 48.03|
|路径切换抑制，484 / 485，dB|9.09 / 9.14|9.09 / 9.14|15.11 / 14.88|
|四名训练说话人索引 5，机械背景|130/160|130/160|130/160|

## 逐帧决策与失败

P1 在双路径连续获胜两跳后，允许残差能量最多为输入两倍的候选按比例缩到输入上限。485 弱声仍只有 12.72 dB。左通道 56 跳选到搜索边界。P2 直接锁定赢家，保留了启动误峰，484 双讲降到 9.22 dB，485 纯回声全静音触发原门槛。P3 只在主峰不变、第二系数绝对值大于第一系数的 20% 时保护获胜估计。490 双讲也从 5.75 提升到 6.68 dB。

P4 排除旧峰、P5 在主峰更换时平移均无收益。P6 把提前出现的次峰视作新主峰，P7 排除旧反射，两者只到 9.46 / 9.38 dB。P8 在失效瞬间搜索，参考历史尚不连续。P9 延后到可训练时，P10 保护连续获胜两次的路径，均只到 9.08 / 9.13 dB。484 第 253 跳已找到新路径，第 256 跳首次获胜的提案被旧峰覆盖。

P11 在一次获胜后暂停刷新，输出仍要求两次获胜。失效后仅在参考连续时扫描一次，比较二阶差分的归一化相关，每四个样点取一，平方相关超过 0.5 且两条延迟均合法才按相同间距重新拟合。两通道独立，原分区训练继续。仅适合两条路径近似同步平移，封存和盲测数据不参与选择。语音开发输出摘要与 V 相同，峰值 800 仍有 28 项失败，4000 有 2 项。固定跟踪压力中持续移动后段 8.19 dB，突变最初五跳 0 dB。独立缺失窗抑制 0.128 dB，恢复段 18.08 dB。整段缺口指标不能代表缺失窗。

## 复现

从仓库根目录运行，语音包沿用[开发许可与数据角色](README.zh-CN.md)。以实际获准的压缩包路径设置 FSDD。V 去掉最后三个开关，P3 仅去掉最后一个。新增开关默认关闭。

```sh
rtk proxy cmake -S research/acoustic_lab -B build/acoustic/chain103/P11 -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON -DACOUSTIC_PROJECT=ON -DACOUSTIC_HOLD=ON -DACOUSTIC_RELOCK=ON
rtk proxy cmake --build build/acoustic/chain103/P11 -j 4
rtk proxy cmake -E chdir build/acoustic/chain103/P11 ctest --output-on-failure
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/acoustic/chain103/P11 docs/research/frontend-evolution-v1/FE_F10_484.results.json
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/acoustic/chain103/P11 docs/research/frontend-evolution-v1/FE_F10_484.results.json --extended
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/acoustic/chain103/P11 "$FSDD"
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/acoustic/chain103/P11 "$FSDD" --mode spatial
```

ARM 使用 GCC 6.3.1 硬浮点静态链接及证据中的 arm_extra，按[上轮](CHAIN102.zh-CN.md)执行 partition_verify、tracking_stress 和仿真回放。主机、ARM 仿真和 ASan/UBSan 各 8/8，仿真整链与主机最大差 1 PCM，18 项仿真及消毒器回放均通过。缺少 SHADOW 时单开 RELOCK 应配置失败。MDF 与 NLMS 各 66/66，三个固定配置各 10/10。

## 设备成本与未达项

ARMv7 合成回放，每程序 nice 19，限时 30 秒，各模式两次。partition 连续训练 160 跳，相对原 11.11286 / 11.03776 CPU 秒，均值加速 23.04 / 22.07 倍。状态 652000 / 652016 字节。paced 每次统计后 115 跳，线程计算最大 4.75 ms，响应超期分别为基础 1、8 和空间 5、4。未满足百倍及零超期。

另测 switch 和 colored 两组同节拍负载，第 90 跳同步移动双路径。白噪声在主机未触发搜索，保留负例。十点滑动和除以五的有色输入在主机第 90 跳触发，94 跳后以逐通道残差小于输入能量千分之一检查。设备同输入四次各八跳窗口线程峰值最大 8.80 ms，响应峰值 19.51 ms，累计两跳超期。设备未插桩确认分支。仅测离线合成负载，未采集现场声音。

下一步先独立处理弱声起始损伤和缺失参考，再评估持续移动、活动误判、调度尾延迟与独立录音。未更改增益、空间抑噪、生产配置或默认选择。

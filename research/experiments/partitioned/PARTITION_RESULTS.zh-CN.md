# 分区回声估计与 ARM 实测

已通过原合成窗口对照。**实机整链 16 ms 截止时间未通过**。单核需求从上一轮约 4.3 核降至约 0.21 核。原算法仍是默认模式。输入、功耗、长稳、真实声学质量及生产应用内的调度尚未验证。

[原实测](../performance/ARM_COST.zh-CN.md) · [分区协议](PARTITION_PROTOCOL.zh-CN.md) · [向量化](PARTITION_VECTOR.zh-CN.md) · [定时诊断](PARTITION_PACING.zh-CN.md) · [数据和失败版本](partition_results.json)

## 实现和失败记录

新增 ECHO_PARTITIONED 模式，按 256 点输入缓存 14 个参考谱、7 跳双路输入，先使用过去的系数输出，再投影更新。只有连续可训练时每三跳重用一次七跳前的样本。强单径在完整历史窗验证后才用于下一跳，误差突升时保护近端，失配过大时允许重学。复用原长滤波缓冲保存谱、抽头和旋转因子。模式中 FIR 计数分别表示允许更新和冻结的跳数，不计重复训练次数。延迟仍由频谱后级决定。

* 单独缓存 13 位倒序增加 16 KiB，实机基础 CPU 11.30 秒，对照 10.84 秒，停用。
* 首版分区双讲仅 14.75 dB。分区幅值加权、待选抽头、衰减先验、功率平滑均有反例。冻结使双讲改善，但误阻路径重学，加入能量比条件后修正。动量未达到密集路径基线。
* 四跳重用一次密集衰减 55.65 dB，仍低于原对照。三跳版通过。末分区只取零阶，缓存短变换蝶形和位倒序。ARM 版只将短 FFT 的中间蝶形改为 NEON 单精度，频谱状态仍为双精度。
* 早期复核脚本把缺口与恢复按行号配对，可能漏检恢复。现按场景、起止点和模式配对，拒绝重复项。下表取修复后重跑的 ARM 仿真结果。首次严格编译发现枚举比较警告，已修复并复测。

|合成窗口|原校正 dB|向量分区 dB|
|---|---:|---:|
|单径|72.40996|72.41119|
|密集|55.93423|57.00561|
|双讲扣除干净近端后|26.55328|54.16575|
|参考缺口|0.127959|0.127959|
|恢复|18.078217|18.078223|
|路径改变后|-0.38493|3.82289|
|1536 点晚到|70.36270|70.36319|

双讲近端投影由 0.99904549 变为 0.99994653。向量版与分区双精度主机相比，八例残差最大差 0.002138 PCM 以内，基础和空间整链 PCM 逐样点相同。静音和纯近端保持不变。合成开发样例存在选参偏差，未证明真实场景泛化。缺口段依然几乎无法衰减。

## 实机时序

Linux ARMv7，16 kHz 合成输入 160 跳，前 45 跳启动，后 115 跳统计。每个程序只处理当前流。向量版整链状态基础 905704 B，空间 905720 B，比原分帧版增加 9336 B。所有向量实机程序输出校验和均为 2075101168，与同架构仿真吻合。

|程序|基础两轮稳定超期|空间两轮稳定超期|
|---|---|---|
|连续计算 nice 19|5、11|9、12|
|连续计算普通优先级|12、22|2、16|
|16 ms 节拍普通优先级，函数墙钟|22、18|15、6|
|节拍线程 CPU|0、0|0、0|
|节拍计划唤醒至返回|51、38|34、29|

连续计算八次单核折算 20.77% 到 22.25%。节拍复测最大线程 CPU 5.859 ms，计划到返回最慢 95.876 ms。单独将新建探针限制在核 0 或 1，基础响应仍超期 19、31 跳，空间 65、37 跳。系统一分钟负载约 27，测试期间存在明显等待与积压。单核绑定没有解决问题。数据不能区分所有等待来源，未调整服务、实时权限或系统配置。下一步应在代表性并发负载下同步测采集回调、排队、计算及交付时刻，再评估独立工作线程和调度预算。不通过扩大缓冲隐去超期。

## 复验

从仓库或解包根目录运行。GCC 9.4 主机与 GCC 6.3.1 ARMv7 hard-float，后者增加 -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard 和静态链接。交叉构建沿用以下开关并额外设置 -DACOUSTIC_VECTOR=ON。数据 variants 中的选项按不同候选分开记录。低层实验开关保持默认关闭。

```sh
cmake -S research/acoustic_lab -B build/lab -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3
cmake --build build/lab -j 4
cmake -E chdir build/lab ctest --output-on-failure
python3 -B -m tools.codex_assets.acoustic_lab.partition_verify build/lab
python3 -B -m tools.codex_assets.acoustic_lab.partition_verify build/lab --arm armv7/bin --emulator /usr/bin/qemu-arm-static
python3 -B -m tools.codex_assets.acoustic_lab.echo_verify build/lab --full --jobs 4
```

C 接口调用 enhancer_create(ECHO_PARTITIONED)。原始 PCM 回放用 enhance_baseline partitioned 或 enhance_spatial partitioned，输入为每跳依次排列的左、右、参考三组 256 点小端 PCM16。同名程序省略参数仍走旧对照。partition_baseline 与 partition_spatial 连续测量，paced_baseline 与 paced_spatial 按绝对节拍测量。三跳双精度低优先级第一轮收录摘要，其余结果在 runs 中。无独立设备授权时仅在主机与仿真下复验。

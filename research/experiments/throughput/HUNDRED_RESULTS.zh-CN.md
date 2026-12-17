# 整链百倍目标与架构复审

**未达到百倍，保留研究候选，默认实现不变。** [实验协议](HUNDRED_PROTOCOL.zh-CN.md) · [原基线](../performance/ARM_COST.zh-CN.md) · [34 次设备测量与数值结果](hundred_results.json) · [下一代架构](HUNDRED_DESIGN.zh-CN.md)

## 分母和失败条件

基准取原实机处理 2.56 秒音频所耗 CPU 秒，基础 11.112863657，空间 11.037760524。加速比为基准耗时除以同模式候选两轮耗时的算术均值。按 100 倍折算，每跳平均 CPU 时间上限分别为 694.55 和 689.86 μs。若要求在本轮复测的向量版上再快 100 倍，相应上限只有 33.82 和 34.61 μs。倍率以整链为准，单核需求、单帧时限、512 点算法延迟、声学质量和内存另行核验。

固定 ARMv7、16 kHz、双麦、同步播放参考、每跳 256 点、160 跳，计入启动、测试信号构造和校验，不含程序创建与释放。连续测量 nice 19，节拍测量普通优先级。前者 CPU 计时在主循环外，墙钟按单跳统计。后者同时记录线程 CPU、调用墙钟、从计划时刻至返回的响应时间。不同轮的负载与频率没有锁定，原始分母来自前次实机，不能把百分之几的差异解释成确定收益。

|构建|基础 CPU 秒均值|空间 CPU 秒均值|相对原始基础 / 空间|
|---|---:|---:|---:|
|origin100 向量对照|0.54106|0.55375|20.54 / 19.93|
|roll100 只增量统计|0.52803|0.54408|21.05 / 20.29|
|uniform100 只简化常增益合成|0.53917|0.53141|20.61 / 20.77|
|track100 只暂停收敛后的训练|0.36711|0.35798|30.27 / 30.83|
|mix100 三项组合|0.32771|0.33109|33.91 / 33.34|

组合版单核需求约 12.80% 和 12.93%。基础 0.32100、0.33442 秒，空间 0.32131、0.34088 秒。连续测量稳定段超期分别为 2、3 和 0、9。按节拍后四组线程最大计算时间 5.082 ms 以内，调用墙钟超期 0、3、1、1 跳，计划到返回超期 5、8、2、2 跳，最慢 33.93 ms。没有实现零超期。相较上轮节拍测量，系统工况不完全相同。

## 同输入分项观测

GNU 链接包装只用于 stages 程序。每个 API 计满 160 次并核对同配置非包装输出。表内为每跳平均线程 CPU 微秒。包装、进程开销和造数使各项之和与非包装计时有差异。每种配置分项只测一次。

|配置|回声|频谱|保护|频谱加保护|
|---|---:|---:|---:|---:|
|原向量基础|2383|366|490|856|
|原向量空间|2380|363|523|886|
|组合基础|1290|258|442|700|
|组合空间|1230|248|421|669|

roll100 在 32 跳历史上增量维护量化后的均值，错开重算频点，强能量退出时立即重算。额外状态 2056 B。主机及 ARM 仿真各模式比较 1048576 个输出样点，均无差异。uniform100 保留噪声和正向频谱，仅在统一增益时按窗平方合成。计时样本中每模式 40960 点有 47 个相差 1 LSB，独立重放复现校验和从 2075101168 变为 1298928397。track100 的停训依据是本帧预测误差与原混合信号的能量比，仍每帧做预测、近端保护和路径检查。计时输入更新 57 跳，冻结 103 跳。它改变收敛行为，单列计数检查，原向量对照仍要求更新 160 跳。组合整链状态 907760 / 907776 B。

## 质量、反例与结论

原八个合成样例通过既有残差和近端对照，密集路径由向量版 57.01 降为 56.53 dB，仍高于原校正 55.93 dB。双讲 54.17 dB。参考缺口期间仅 0.128 dB。组合版主机与同配置 ARM 仿真残差最大差小于 0.00214，八例两种模式整链 PCM 一致。这组对照不证明真实场景音质。

独立新增的[变化路径反例](HUNDRED_STRESS.zh-CN.md)使用 ARM 仿真，以下为第 160 至 319 跳，未用来调参。

|场景|向量对照 dB|组合候选 dB|组合更新跳数 / 320|
|---|---:|---:|---:|
|静态|71.69|62.47|59|
|突然切换|68.40|61.10|124|
|持续变化|8.19|8.19|320|
|弱近端|41.24|41.24|320|

切换后最初五跳为 −1.97 dB，仍有短时放大。弱近端配对投影 0.99467。静态后段出现 9.22 dB 损失，切换后段损失 7.30 dB。持续变化与弱近端没有停训收益。保留这些失败，不能把固定路径倍率外推到全场景。真实语音、真实声场、长稳和应用调度尚未验收。

## 重建

从仓库或研究包根目录执行。工具链为 GCC 9.4 及 ARM GCC 6.3.1 hard-float，CPU Cortex-A7，NEON VFPv4，静态链接。GNU Linux 才提供链接包装诊断。独立开关使用各自的新构建目录。

```sh
cmake -S research/acoustic_lab -B build/lab -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_ROLLING=ON -DACOUSTIC_TRACK=ON -DACOUSTIC_UNIFORM=ON
cmake --build build/lab -j 4
cmake -E chdir build/lab ctest --output-on-failure
python3 -B -m tools.codex_assets.acoustic_lab.partition_verify build/lab --arm armv7/bin --emulator /usr/bin/qemu-arm-static
python3 -B -m tools.codex_assets.acoustic_lab.tracking_stress armv7/control armv7/bin --emulator /usr/bin/qemu-arm-static
python3 -B -m tools.codex_assets.acoustic_lab.guard_history_check armv7/control armv7/bin --emulator /usr/bin/qemu-arm-static
python3 -B -m tools.codex_assets.acoustic_lab.timing_equivalence armv7/control armv7/bin --emulator /usr/bin/qemu-arm-static
```

交叉编译另加 -DACOUSTIC_VECTOR=ON。control 不开 ROLLING、UNIFORM、TRACK。包内 armv7/bin 使用组合选项，分别运行 stages、partition、paced 加下划线及 baseline 或 spatial。增强接口仍须显式选择 ECHO_PARTITIONED，命令行使用 enhance_baseline partitioned 或 enhance_spatial partitioned。

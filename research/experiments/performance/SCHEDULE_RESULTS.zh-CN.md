# 回声求解的实时性与 CPU 用量

后续设备已恢复连接，见[实机测量](ARM_COST.zh-CN.md)。本页保留主机实验结束当时的设备状态。

基线及预算见[分帧](SCHEDULE_PROTOCOL.zh-CN.md)、[有限支撑](COMPACT_PROTOCOL.zh-CN.md)、[CPU](CPU_PROTOCOL.zh-CN.md)。[逐项记录](schedule_results.json)中 timing 为原墙钟，cpu 为附加诊断，后缀 2 表示复测，compare 为相邻构建对照，comparebalancedcontrol 为最终与默认构建对照。主机 x86-64，GCC 9.4.0，Release。合成输入 2.56 秒，稳定段 115 跳。

|累加实验|基础超期|空间超期|结论|
|---|---:|---:|---|
|原算法重建，复用工作区，CPU 诊断|23|23|更新集中|
|scheduled 分帧|115|115|峰值降低，超期次数反增|
|compact 有限支撑卷积|23|23|两次一致|
|finite GCC 复数优化|23|23|首跳仍超期|
|pair 双麦合算|3|0|基础模式仍超期|
|balanced 首跳准备，随后每跳 6 次|0|0|复测均为零|

最终两轮原墙钟最大值依次为基础 13.399、12.574 ms，空间 13.464、13.856 ms。稳定段实时因子 0.414 至 0.425。另用进程 CPU 时钟紧邻复测，对照基础及空间消耗 2.501、2.559 CPU 秒，候选 0.880、0.868 CPU 秒，折合每秒音频占单核 34.36%、33.92%。这是含启动的全段均值。额外诊断中最大墙钟达 15.235 ms。未控制系统负载，跨轮绝对速度不可直接外推，仍需关注调度余量。

首次分帧构建两项内存测试失败，复用正规方程工作区后通过。每流回声状态 822672 B，满足原 1536 KiB 预算与历史压缩实验的 847232 B 目标，后者源于节省 128 KiB。新调度比同源默认构建多 24 KiB 活动系数。整链基础与空间在主机为 896384、896400 B，在 ARMv7 仿真为 896368、896384 B。仅结构体，未包含栈、调用方缓存、分配器和系统开销。

两次分帧与冻结旧程序对照均逐字节一致。最终与同源默认构建七场景双路残差最大差 1.28e-11 以内，两模式 PCM 完全一致，更新及接受拒绝计数相同。额外计时信号在双麦合算后校验和由 3772714131 变为 939866880，重建输入重现两值，最大差 1 LSB。与独立数值实现对照，主机、消毒器及 ARMv7 仿真七场景均满足 0.01 和 1 LSB 限制，各 7 项 CTest 通过。原双后端既有构建各 66 项通过。没有新增真实语音评价。

## 重建

从根目录执行，选项顺序对应表格。单独复现中间项时仅保留到该项为止的选项，在新目录构建。原模式逐字节比较省略 --numerical。交叉编译使用 GCC 6.3.1、Cortex-A7、NEON VFPv4、hard-float 与静态链接。

```sh
cmake -S research/acoustic_lab -B build/control -DCMAKE_BUILD_TYPE=Release
cmake --build build/control -j 4
cmake -S research/acoustic_lab -B build/lab -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON
cmake --build build/lab -j 4
cmake -E chdir build/lab ctest --output-on-failure
python3 -B -m tools.codex_assets.acoustic_lab.compare_schedule build/control build/lab --numerical
python3 -B -m tools.codex_assets.acoustic_lab.compare_schedule build/control build/lab --numerical --timing
python3 -B -m tools.codex_assets.acoustic_lab.echo_verify build/lab --full --jobs 4
build/lab/timing_baseline
build/lab/timing_spatial
build/lab/cpu_baseline
build/lab/cpu_spatial
```

旧版 CTest 如不支持 --test-dir，应在构建目录执行 ctest --output-on-failure 并确认运行了 7 项。CPU 诊断需 Linux 进程时钟。设备连接被拒，物理测量 BLOCKED。恢复后先核对平台、并行业务和可用内存，再测进程峰值、系统可用内存低水位、每秒音频 CPU 时间及超期分布。不得把本次结果当作实机或声学验收。

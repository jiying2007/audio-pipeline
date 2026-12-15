# 双麦语音增强实验室

首次构建请先看[研究导航与固定配置](../README.zh-CN.md)。本页提供独立构建和单变量实验入口。

[整链百倍目标复审](../experiments/throughput/HUNDRED_RESULTS.zh-CN.md)记录分阶段耗时、合成反例及复验入口。所有新开关默认关闭。

[分区模式及 ARM 实测](../experiments/partitioned/PARTITION_RESULTS.zh-CN.md)提供当前研究包的构建选项和入口。分区模式需要显式选择，现有默认接口仍保留对照。

本实验研究双通道声学信号中的回声估计、频谱降噪和弱语音保护。所有算法按输入、状态和输出定义，可独立编译与测量。音频采集、播放、设备驱动和业务策略由调用方决定。

## 快速复验

默认构建保留对照。分帧实验包中的预编译程序启用了五个实验选项，复现命令和资源测量范围见[分帧实验结果](../experiments/performance/SCHEDULE_RESULTS.zh-CN.md)。

从源码树或解包后的根目录运行。需要 CMake 3.16 以上、C11 编译器、Python 3.8 以上及 NumPy，实测 NumPy 1.24.4。回放程序使用小端数据。预编译的 Linux x86-64 包可先运行 `sha256sum -c SHA256SUMS`，再用 `host/bin` 替换命令里的 `build/lab` 跳过构建。

```sh
cmake -S research/acoustic_lab -B build/lab -DCMAKE_BUILD_TYPE=Release
cmake --build build/lab -j 4
python3 -B -m tools.codex_assets.acoustic_lab.verify build/lab
python3 -B -m tools.codex_assets.acoustic_lab.echo_verify build/lab --full --jobs 4
python3 -B -m tools.codex_assets.acoustic_lab.residual_report build/lab
```

在构建目录执行 `ctest --output-on-failure`，检查状态、非法输入、通道约定和分段等价性。verify 现场合成信号并输出误差和摘要，不需要下载录音。可另传 `--san` 指定消毒器频谱程序，或同时传入 `--arm` 构建目录和 `--emulator` 仿真程序。只使用可信本地构建。

## WAV 对照

双麦输入使用 16 kHz 双声道 PCM16。有播放时必须提供同步且等长的 16 kHz 单声道 PCM16 参考。无播放时显式使用 `--no-render` 替代 `--render render.wav`。输出路径必须尚不存在。整段处理使用内存，建议先做短时实验。

```sh
python3 -B -m tools.codex_assets.acoustic_lab.wav mic.wav baseline.wav --render render.wav --build build/lab
python3 -B -m tools.codex_assets.acoustic_lab.wav mic.wav spatial.wav --render render.wav --mode spatial --build build/lab
python3 -B -m tools.codex_assets.acoustic_lab.wav mic.wav control.wav --render render.wav --reference --build build/lab
```

baseline 以单通道后级保护弱声。spatial 用双麦一阶差分的和差能量比调节混合支路的高频平滑。带参考时默认调用纯 C 整链。无播放时跳过回声估计，保留 C 频谱与语音保护。Python 用于文件读写及实验编排。选项 `--reference` 将回声和频谱运算切回 NumPy 对照。输出补偿 512 点延迟，长度等于输入。

## 带播放参考的纯 C 整链

包含 `acoustic_enhancer.h`。链接一个后级库和 `libacoustic_spectrum.a libacoustic_echo.a -lm`。在流开始时调用 `enhancer_create(ECHO_CORRECTED)` 并检查返回值，稀疏对照可选择 ECHO_SPARSE。每流独占一个实例。每跳左右原始麦克风、同步播放参考及输出各为 256 个 PCM16 样点。

```c
#include "acoustic_enhancer.h"

int process_hop(acoustic_enhancer *state, const int16_t *left,
                const int16_t *right, const int16_t *render, int16_t *out) {
    return enhancer_process(state, left, right, render, ECHO_HOP, out);
}
```

参考暂缺时送零，采集时间轴中断时调用 enhancer_reset。结束时送两跳零，再调用 enhancer_destroy。enhancer_get_stats 返回稀疏更新及 FIR 采用、拒绝次数。enhance_baseline 和 enhance_spatial 从标准输入逐跳接收原左、原右、参考各 256 点，标准输出为保留延迟的单声道 PCM16。每 1280 点进行集中更新，当前版本用于离线和计算验证，不能假设每次回调可在 16 ms 内完成。

[回声协议](../experiments/echo/ECHO_PROTOCOL.zh-CN.md) · [验证与限制](../experiments/echo/ECHO_RESULTS.zh-CN.md)

## C 流式接口

如果没有播放或已有外部回声残差，可选用较小的 `acoustic_stream.h` 接口。在 CMake 中链接 `guard_baseline` 或 `guard_spatial`，二者导出相同符号。手工链接时选择一个后级静态库，再链接 `libacoustic_spectrum.a -lm`。只研究频谱时可单独链接后两者，使用 `acoustic_spectrum.h`。不要同时链接两种后级。

```c
#include "acoustic_stream.h"

int enhance(acoustic_stream *s, const int16_t *left, const int16_t *right,
            int16_t *out) {
    return acoustic_stream_process(s, left, right, NULL, NULL, 256, out);
}
```

- 一个流独占一个 `acoustic_stream_create()` 返回的实例。检查空指针，断流时调用 `acoustic_stream_reset`，结束后调用 `acoustic_stream_destroy`。每跳不做堆分配。
- 上例用于无播放信号。每次传入左右各 256 点原始 PCM16，输出单声道，缓冲区不得重叠。每跳 16 ms。结束时再输入两跳零以取回缓存尾部。
- 有播放时第四个参数传入本跳单通道参考，第五个参数传入外部消回声模块给出的同步双声道残差。残差按左右交错排列，共 512 个 double，采用 PCM16 幅度单位，必须有限且绝对值不超过 10¹²。原始左右通道仍供空间控制使用。两个可选参数须成对出现。组合 C 接口自身不估计回声。
- 返回 0 表示成功，−1 表示参数无效且处理状态未推进。单独调用频谱模块时延迟为一跳，后级再增加一跳。算法延迟不含采集、调度或声学传播。

## 科学证据与适用范围

[频谱协议](../experiments/frontend/PROTOCOL.zh-CN.md) · [流式协议](../experiments/frontend/STREAM_PROTOCOL.zh-CN.md) · [频谱数值记录](../experiments/frontend/numerics.json) · [后级配对记录](../experiments/frontend/guard_checks.json)。后级采用 24 位历史功率和仅用合成信号训练的冻结检测器。频谱模块使用 512 点正弦窗、50% 重叠，以一次复数 FFT 同时计算和、差频谱。逐频点估计差通道噪声，结合时域相关和保持计数计算增益，再逆变换叠加。

|模块|主机状态 B|ARMv7 仿真状态 B|
|---|---:|---:|
|频谱|24,592|24,592|
|组合基础模式|69,600|69,592|
|组合空间模式|69,616|69,608|

上表是不含回声模块的状态，不含调用栈与分配器。带参考整链状态见回声验证报告。主机、ASan/UBSan、ARMv7 QEMU 各通过七项 C 测试。八类合成信号及双模式 WAV 对照最大偏差 1 个 PCM 量化单位，见[本轮结果](../experiments/echo/echo_numerics.json)。原后级在三端各有 175 条历史配对记录。不能将这些历史记录视为带参考整链的新测量。

此前开发语音评价为两种模式各 129/160，空间控制只在部分合成噪声上有可测收益。当前仍需独立的多方向、多距离双麦录音及可追溯的干净近端信号。ARMv7 包以 Cortex-A7、hard-float、NEON VFPv4 编译，未测物理设备时延、CPU 或功耗。

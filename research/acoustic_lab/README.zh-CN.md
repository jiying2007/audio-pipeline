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

分区模式现在按需分配工作区。用 `enhancer_mode_bytes(mode)` 查询具体模式的申请字节数，原 `enhancer_state_bytes()` 仍返回所有模式的最大值。状态量不含分配器、栈或调用方缓存。

可选的 `ACOUSTIC_GAP_TRACK` 要求 GAP_ANGLE，增加弱声尾段保护、晚起声估计及双点插值求解，默认关闭。见[第 108 轮](../experiments/end_to_end/CHAIN108.zh-CN.md)。

ACOUSTIC_FFT_SWAPS 默认关闭，正逆变换共用置换缓存。详见[第 125 轮双讲分频恢复与 FFT 置换缓存](../experiments/end_to_end/CHAIN125.zh-CN.md)

`ACOUSTIC_SORTED_NOISE` 默认关闭，增加 512 字节有序统计缓存。详见[第 124 轮弱声损伤定位与稳态统计更新](../experiments/end_to_end/CHAIN124.zh-CN.md)

`ACOUSTIC_PACKED_PRIOR` 依赖三跳模型，`ACOUSTIC_KEEP_NOISE` 另需 `ACOUSTIC_EVIDENCE`，均默认关闭。后者复测存在语音损伤。`render_clock_observe` 接收同步计数，绝对位置仍需外部提供。详见[第 123 轮噪声历史与时钟估计](../experiments/end_to_end/CHAIN123.zh-CN.md)

`ACOUSTIC_TEMPORAL_PRIOR` 默认关闭，依赖 `ACOUSTIC_BAND_PERSIST`。`render_cache_read_clocked` 仅在已知相位和时钟比时使用，成功返回 1。详见[第 122 轮三跳语音检测、分区更新与参考时钟补偿](../experiments/end_to_end/CHAIN122.zh-CN.md)

已知同步首样点时，`render_cache_read_samples` 从一个或两个完整跳复制 256 点。只有返回 1 时输出有效，缺历史返回 0，参数错误返回 −1。详见[第 121 轮播放参考按样点读取与弱声保真复测](../experiments/end_to_end/CHAIN121.zh-CN.md)

`ACOUSTIC_BAND_PERSIST` 依赖 `ACOUSTIC_PEAK_PAIR`，只恢复缓冲跳。`ACOUSTIC_SHORT_BLOCKS` 分组重算短窗历史，增加 1696 字节。两者默认关闭。详见[第 120 轮连续频带起声保护与延迟参考恢复](../experiments/end_to_end/CHAIN120.zh-CN.md)

同一时钟下已知丢帧时，可在恢复前调用 `render_adapter_skip_to(&adapter, resume)`，传入下一帧序号，成功返回 0，无效返回 −1。Linux 可单独构建 `scheduling_baseline`、`scheduling_spatial` 记录线程切换。详见[第 119 轮已知丢帧恢复、调度诊断与第 118 轮计时勘误](../experiments/end_to_end/CHAIN119.zh-CN.md)

`ACOUSTIC_UNIT_UPDATE` 仅适用于等权分区，与 WEIGHT、DECAY 互斥，默认关闭。定时回放的 `deadline_misses` 记录超期跳的积压、剩余启动延迟、执行墙钟和线程时间，单位纳秒。详见[第 118 轮多延迟双讲保护与逐帧超期诊断](../experiments/end_to_end/CHAIN118.zh-CN.md)

`ACOUSTIC_FADE_SENSITIVITY` 依赖 PAIR_FADE，默认关闭。16 kHz 单路已同步播放副本可用零初始化的 `acoustic_render_adapter`，串行调用 `render_adapter_push` 提交 160 点，返回 1 表示完整跳已发布，0 表示未发布，−1 表示参数或顺序错误。用 `&adapter.history` 按同起点的 256 点跳号查询。断流重置适配器并重置前端，禁止混用直接写入。详见[第 117 轮双路混合、弱声释放与参考分帧](../experiments/end_to_end/CHAIN117.zh-CN.md)

`ACOUSTIC_PAIR_FADE` 依赖 PEAK_PAIR，仅在最后一个保护跳放宽双峰判据，默认关闭。`acoustic_render_cache.h` 提供独立的 32 跳缓存。每路零初始化，由同一线程串行调用 `render_cache_push` 保存已同步的实际播放帧，再用 `enhancer_process_indexed` 按同一时基的绝对跳号处理。有效主参考优先，未命中保持缺口。跳号重用或采集断流时同时调用 `render_cache_reset` 与 `enhancer_reset`。详见[第 116 轮分频更新、弱声释放与参考副本](../experiments/end_to_end/CHAIN116.zh-CN.md)

`ACOUSTIC_PEAK_PAIR` 只加强已有保护期内的缓冲帧，默认关闭。测试配置 `-DACOUSTIC_FREEZE_AFTER=128` 额外生成仅供离线隔离的 `echo_frozen`。见[第 115 轮分区更新隔离与弱声保护](../experiments/end_to_end/CHAIN115.zh-CN.md)

`ACOUSTIC_BAND_LIMIT` 依赖 EARLY_BAND，默认关闭。新房间仍有退化，详见[第 114 轮运动双讲限幅和失败复测](../experiments/end_to_end/CHAIN114.zh-CN.md)

`ACOUSTIC_FIXED_FFT` 依赖 VECTOR，固定分区变换长度。`ACOUSTIC_EARLY_BAND` 依赖 BAND_TRACK，在双麦共同分量与差分功率相近时提前恢复频带，仍有运动双讲退化反例。两个实验独立且默认关闭，见[第 113 轮](../experiments/end_to_end/CHAIN113.zh-CN.md)。

`ACOUSTIC_DRY_SKIP` 跳过零残差处理和单位增益计算。`ACOUSTIC_PLANAR` 依赖 VECTOR，将分区 FFT 实部和虚部分开存储。两者默认关闭，与 ROLLING 的组合见[第 112 轮](../experiments/end_to_end/CHAIN112.zh-CN.md)。

`ACOUSTIC_DETAIL` 依赖 RESERVE，默认关闭。在缓冲跳内有条件地恢复弱起声频带，并按未修改输出限制该跳能量。见[第 111 轮](../experiments/end_to_end/CHAIN111.zh-CN.md)。

`ACOUSTIC_FAST_TRACK` 依赖 RECENT 和 STEP_UP，与 STEP_HIGH 互斥，默认关闭。定时基准新增启动延迟与响应超期分类，见[第 110 轮](../experiments/end_to_end/CHAIN110.zh-CN.md)。

`ACOUSTIC_GAP_REFRESH` 依赖 GAP_TRACK，可逐跳重估近端方向并构建 motion 基准。`ACOUSTIC_EVIDENCE` 依赖 ONSET，使用相邻帧平均分数确认弱起声。两项默认关闭，见[第 109 轮](../experiments/end_to_end/CHAIN109.zh-CN.md)。

可选的 `ACOUSTIC_GAP_ANGLE` 要求 GAP_NEAR，使用首个参考缺失跳中仍可预测的回声前缀估计近端整数时差，默认关闭。参见[第 107 轮](../experiments/end_to_end/CHAIN107.zh-CN.md)的适用范围和诊断命令。

可选的 `ACOUSTIC_GAP_LEVEL` 要求 GAP_PAIR，`ACOUSTIC_GAP_NEAR` 要求 GAP_LEVEL 并假设居中近端，`ACOUSTIC_RECENT` 要求 REPLAY。均默认关闭。详见[第 106 轮](../experiments/end_to_end/CHAIN106.zh-CN.md)的偏轴反例和复验。

可选的 `ACOUSTIC_GAP_PAIR` 依赖 DIRECT、CONTINUITY、BOUND。在零参考窗口内检查两路信号是否符合此前验证的回声时差和幅度关系。可选的 `ACOUSTIC_BAND_TRACK` 用相邻频点的和差功率跟踪共同信号。两项默认关闭，见[第 105 轮](../experiments/end_to_end/CHAIN105.zh-CN.md)的适用条件和反例。

可选开关 `ACOUSTIC_ONSET` 用连续两帧检测分数保护弱声起始，默认关闭。离线诊断工具 `onset_trace --paired` 可扣除同背景无语音输出。参见[第 104 轮](../experiments/end_to_end/CHAIN104.zh-CN.md)。

依赖 `ACOUSTIC_SHADOW` 的可选研究开关 `ACOUSTIC_PROJECT`、`ACOUSTIC_HOLD` 和 `ACOUSTIC_RELOCK` 分别控制输出能量投影、反射延迟保护和失效后的延迟搜索。均默认关闭。参见[第 103 轮的构建与压测](../experiments/end_to_end/CHAIN103.zh-CN.md)。

`enhancer_process_valid` 的 valid 参数为 0 时忽略参考指针并按零参考推进一个时隙，为 1 时要求完整参考。缺口期间不会重建已经丢失的播放样点。采集不连续须另行复位。使用 `ACOUSTIC_ACTIVITY` 时，`enhancer_activity` 读取最近输出时隙的增益处理前语音判决，首次处理前及复位后返回 -1。手动链接时需要相同的编译宏。参见[第 102 轮](../experiments/end_to_end/CHAIN102.zh-CN.md)的回归与限制。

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

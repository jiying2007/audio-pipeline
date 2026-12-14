# F10 单流双麦离线研究工具

这是第 457 至 459 批的自包含源码包。双麦频谱分析、最近 10 跳相关性、100 跳历史中心化、五跳差分、请求判据、分频处理与合成都在 C 内完成。Python 仅用于 WAV 读写、准备初始校准及检查结果。每流 61216 B，含 9432 B 判据状态。模型在 [decision.h](decision.h) 固定，禁止根据独立评价结果改动。

适用于有校准录音的单段运动背景研究。未接入 AEC、AISpeech、QIVW、播放参考或设备驱动。原双麦开发窗通过。独立语音评价为 80/240 声学通过，2/240 联合通过，不能据此用于产品。任何输出都建议先离线核听。

## 从解包根目录构建

验证环境为 Linux x86_64、GCC 9.4.0、CMake 3.16.3、Python 3.8、NumPy 1.24.4。只编译 C 不依赖 Python。使用小端机器和 IEEE 754 二进制浮点。

```sh
sha256sum --check --quiet SHA256SUMS
cmake -S tests/research/f10_reference/online -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 2
cmake -E chdir build ctest --output-on-failure
python3 -B tools/codex_assets/f10_online_check.py build/f10_online
```

请确认 CTest 显示 1/1。C 测试检查双流隔离、失活、非有限输入和复位。Python 检查在系统临时目录生成格式测试向量，不需要真实音频。完整仓库内的 `--original` 另需有使用权的本地研究录音。独立包内的 frozen 为 451 生成源，配置时核对四份 SHA-256。开发仓直接配置时用 `-DSOURCE=/绝对路径/到/451生成目录` 指向相同四份源。

## 处理自己的 WAV

准备三份 16 kHz 双声道有符号 16 位 PCM WAV。左右为同一套设备的两个同步麦克风，通道顺序和采集增益保持相同。校准录音不能含目标语音。下面的文件名均是使用者本地路径，包内不提供录音。

|文件|要求|
|---|---|
|quiet.wav|静止背景，正好 16000 个双声道样点|
|motion.wav|相同工况的运动背景，正好 16000 个双声道样点|
|input.wav|待处理的单段连续运动录音，非空，长度无需对齐 160|

```sh
python3 -B tools/codex_assets/f10_online_wav.py --program build/f10_online --quiet quiet.wav --motion motion.wav --input input.wav --output result.wav --dry-run
python3 -B tools/codex_assets/f10_online_wav.py --program build/f10_online --quiet quiet.wav --motion motion.wav --input input.wav --output result.wav
python3 -B tools/codex_assets/f10_online_wav.py --program build/f10_online --bypass --input input.wav --output first-mic.wav
```

输出路径须不存在。默认整段启用运动模式。若运动校准片段中部分窗无运动，可用 `--selection flags.json` 提供 99 个布尔值的 JSON 数组，每个值对应从样点 0 起、步长 160、长 320 的校准帧，至少有一帧为真。默认使用全部 99 帧。旁路直接核对第一麦，不需要校准。WAV 适配器会在内存中读取整段，子进程限时 120 秒。建议长录音直接使用下方流接口，不能切段重置后声称连续等价。

输出为等长 16 kHz 单声道 PCM16。末尾补齐后追加一跳冲洗，去掉首跳延迟，四舍到最近偶数并饱和到 S16；返回 frames、clipped 与 bypass。clipped 非零表示发生饱和。原研究分数按量化前浮点输出计算。

## C 流协议

程序从标准输入读取二进制。先传连续 161 个 float 静止功率值、两个 double 运动中频及高频功率值，共 660 字节。后续每跳一个活动字节和 160 对交错 float 样点，幅度单位与 S16 一致。活动字节 0 表示旁路并清除判据历史，1 表示运动。输入每跳 1281 字节。每跳输出 162 个 float，前 160 个为延迟一跳的第一麦处理结果，随后为掩码与请求。仅在两者同时非零时执行补充释放。实时接入还需处理标准流缓冲及退出冲洗。无播放参考输入。

可通过 `f10_online_wav.py` 的 calibration 函数核对功率定义。默认模型依赖固定 16 kHz、双麦和每跳 160 点假设。ARM 证据限 Cortex-A7 指令仿真，未测设备时延、功耗或长稳。

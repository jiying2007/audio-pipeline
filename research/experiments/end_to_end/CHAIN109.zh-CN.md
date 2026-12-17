# FE-CHAIN-109 缺口内换向、弱起声与实机响应

[上轮基线](CHAIN108.zh-CN.md) · [输入、试验记录与程序摘要](chain109.json) · [数据许可和 CPU 口径](README.zh-CN.md)

Z109 仅作研究候选。两个开关默认关闭。保持原验收线，未通过全面替代验收。

## 分步选择

上轮追加的 8 个合成场景本轮全部转为开发用途。要求双通道 RMS 小于 10 PCM、投影 0.9 至 1.1，同时保留原 9 项与 40 段训练录音诊断。均只使用当前和历史跳。

|实验|变量与结论|
|---|---|
|I109|每跳重新检查对齐差分的整数峰。换向误差降至 8.19，但四分之一与四分之三采样的 RMS 回升至 11.79、10.94。|
|F109|保留已知分数主峰。未知方向的相邻峰都超过 0.21、和超过 0.52、差小于 0.15 时尝试半采样。合成 8 项通过，训练录音第 18 号从 6.35 退化至 10.68，否决。|
|F2|要求两个峰各比其他峰高 0.08 以上。训练录音 39 段不变，1 段从 6.69 降到 6.18。最大 8.91。|
|U109、U2|独立在 Z108 上要求两帧均高于 −1、均值高于 −0.75，再试只收紧当前帧至 −0.75。各通过 136、134，均使第 45 号新增 SI-SDR 失败。|
|U3|改为前帧超过 −0.75、当前超过 −1、均值超过 −0.75。第 67 和 136 号恢复，无新增失败项。|

组合 F2 和 U3。晚起声半采样 RMS 从 18.26 降至 5.42，近端投影从 0.631 升至 0.930。换向从 26.02 降至 8.19，投影从 0.708 升至 0.936。主机及 ARM 仿真均通过 8 项和原 9 项。相同增益和时差的反例仍有 1490.39 PCM 误差。持续运动 8.50 dB。缺失与恢复段分别为 67.78、28.82 dB，仅代表固定合成路径。

四位训练说话人索引 5 的开发窗口两种模式各通过 136/160，原为 134/160。余下 22 个峰值 800、2 个峰值 4000。不得据此推断独立语音质量。下一轮应分开检查保护释放期间的增益误差与起声遗漏。

## ARMv7 短测

每份程序 160 跳，nice 19，30 秒上限，每模式两次，先测旧版再测候选。已核对程序摘要，回收临时文件。负载与频率未锁定，未采集现场语音。下表为同台设备连续计算均值和定时运行两模式共 460 个稳态跳。

|构建|基础 CPU 秒|空间 CPU 秒|最慢线程计算 ms|响应超过 16 ms|最大响应 ms|
|---|---:|---:|---:|---:|---:|
|Z108|0.49729|0.48881|5.48|21|73.28|
|Z109|0.49641|0.51125|5.46|24|33.65|

按历史固定分母为 22.39、21.59 倍。空间模式本轮比同机旧版多耗约 4.6%，未证明加速。状态为 654144、654160 字节，各增加 8 字节。线程计算均未超期，唤醒至完成的响应按计划释放时间起算，包含调度等待。两轮短测无法归因于具体线程。

新增 motion 基准在第 80 至 99 跳隐藏参考，第 82 跳开始叠加半采样弱声。主机 gcov 确认 18 次分数求解。初版沿用连续更新断言，主机退出 5，实机输出 139 次接受、21 次拒绝。按缺口与首个恢复跳单列断言后重建复测，校验值均为 1810777605。初测缺口内响应超时 3/80，复测 1/80，复测缺口线程最长 1.95 ms，响应最长 20.27 ms。保留两批记录，不能视为零超期。

## 复现

按上轮相同环境，使用 chain109.json 中 host_flags 及交叉构建附加项 arm_extra。diagnostic.probe 为 8 项生成代码，参数传入 echo_run。语音按 clips 摘要顺序存储 RMS 与投影。FSDD 指向核验后的训练压缩包。

```sh
rtk proxy cmake -S research/acoustic_lab -B build/acoustic/chain109/Z109 -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON -DACOUSTIC_PROJECT=ON -DACOUSTIC_HOLD=ON -DACOUSTIC_RELOCK=ON -DACOUSTIC_ONSET=ON -DACOUSTIC_GAP_PAIR=ON -DACOUSTIC_BAND_TRACK=ON -DACOUSTIC_GAP_LEVEL=ON -DACOUSTIC_GAP_NEAR=ON -DACOUSTIC_RECENT=ON -DACOUSTIC_GAP_ANGLE=ON -DACOUSTIC_GAP_TRACK=ON -DACOUSTIC_GAP_REFRESH=ON -DACOUSTIC_EVIDENCE=ON
rtk proxy cmake --build build/acoustic/chain109/Z109 -j 5
rtk proxy cmake -E chdir build/acoustic/chain109/Z109 ctest --output-on-failure
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.gap_motion build/acoustic/chain109/Z109 --directions
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.gap_motion build/acoustic/chain109/Z109 --speech-gap "$FSDD"
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/acoustic/chain109/Z109 "$FSDD"
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/acoustic/chain109/Z109 "$FSDD" --mode spatial
```

起声检查仍返回 1。主机、ASan/UBSan、ARM 仿真各 8/8 和两模式各 18 项合成对照通过，主机两模式扩展各 35/35。仿真和主机在 8 项 PCM 比较中最大相差 1。新增方向回归链接旧库时失败。MDF 与 NLMS 各 66/66，三种固定配置各 10/10。

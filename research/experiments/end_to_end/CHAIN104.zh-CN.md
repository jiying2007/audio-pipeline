# FE-CHAIN-104 弱声起始保护与配对诊断

在[上一轮 P11](CHAIN103.zh-CN.md)上保留 U4 作为可选研究候选。最终构建 R 仅整理变量命名和注释。两种模式在主机和 ARM 仿真中分别通过 **134/160**，比原来多 4 个弱声窗口，两种模式恢复的都是索引 61、72、127、153。仍有 26 个失败窗口。设备两次连接均返回 `No route to host`，本轮未测物理设备时延、CPU 或功耗。

[输入角色与许可](README.zh-CN.md) · [假设、构建参数、逐项失败和配对结果](chain104.json)

## 假设与结果

沿用四名训练说话人索引 5 的 40 段录音和两组机械背景、两档幅度。未使用独立数据选参。原门槛逐项保留，噪声至少下降 3 dB，SI-SDR 最多损失 0.3 dB，起始与全段增益最多损失 1 dB，削波不可增加。按已有通过视图和每个失败分量复查退化。以下为基础模式开发筛选，不能对同一输入的多次重放重复计数。

|候选|操作|通过数|决策|
|---|---|---:|---|
|P11|上轮基线|130|对照|
|U1、U2|40 至 123 频点，功率超过加底噪的历史均值 14 或 9 倍|130、130|无净收益|
|U3|30 至 119 频点归一化功率和超过 135|130|无净收益|
|U4|连续两次检测分数超过 −0.75，沿用五跳保护与渐退|134|保留|
|U5a|放宽至 −1.0|137|索引 45 新增 SI-SDR 失败|
|U6|收紧至 −0.5|131|收益较低|
|U7|单次分数介于 −0.25 与 0 之间，短渐退|131|收益较低|
|U8|U5a 在历史输出与输入功率比超过 0.4 时缩至三跳|135|索引 45 仍新增失真失败|

U4 复用已有检测器，逐实例保存上一帧提示。复位时清零。仅延长缓冲音频保护，不重置稳态噪声估计，保持两跳 512 点整链延迟。默认关闭。起始损伤从 27 项降至 21 项，整体增益从 13 项降至 12 项，失真仍有 2 项。失败原因可重叠。24 个失败窗口的峰值为 800，另 2 个为 4000。

## 配对诊断

选定候选后，单独运行基础模式的同长度、同背景、同参考无语音对照。两路输出对齐后转浮点相减，再投影到干净目标。该差值包含非线性相互作用。原评分与失败判定不读取差值。P11 与 R 各 160 行原指标、失败及输出摘要在开启诊断前后相同。

R 的 21 个起始失败中，17 个前 80 ms 增量投影低于 10 的 −1/20 次幂，另 4 个为 26、67、120、156。应分别检查前者的缓冲衰减和后者的背景相关性。该诊断不替代原始混合信号评测。

## 复验

主机、ARM 仿真和 ASan/UBSan 各通过 8/8 及 18 项外部合成对照。主机两种模式均通过 35 项内部扩展。主机与仿真的语音开发输出摘要分别一致。八例数值回放最大差 1 PCM。MDF 与 NLMS 各 66/66，三个固定配置各 10/10。固定持续移动后段 8.19 dB、参考缺失窗约 0.128 dB，仍需独立改进。

从仓库根目录运行，FSDD 指向已核验开发压缩包。模式可换成 spatial。ARM 按上轮工具链构建并追加证据中 arm_extra 的选项，使用 --emulator 指定仿真器。语音程序在未满 160 时按原约定退出 1。

```sh
rtk proxy cmake -S research/acoustic_lab -B build/acoustic/chain104/R -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON -DACOUSTIC_PROJECT=ON -DACOUSTIC_HOLD=ON -DACOUSTIC_RELOCK=ON -DACOUSTIC_ONSET=ON
rtk proxy cmake --build build/acoustic/chain104/R -j 4
rtk proxy cmake -E chdir build/acoustic/chain104/R ctest --output-on-failure
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/acoustic/chain104/R "$FSDD" --mode baseline --paired
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/acoustic/chain104/R docs/research/frontend-evolution-v1/FE_F10_484.results.json
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/acoustic/chain104/R docs/research/frontend-evolution-v1/FE_F10_484.results.json --extended
```

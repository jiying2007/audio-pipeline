# FE-CHAIN-108 参考缺失时的晚起声与分数时差

保留 Z108 为可选研究候选，ACOUSTIC_GAP_TRACK 依赖 GAP_ANGLE，默认关闭。[基线 Z107](CHAIN107.zh-CN.md) · [冻结方案、输入与完整结果](chain108.json) · [开发数据许可](README.zh-CN.md)

## 分步实验

16011 至 16020 均已用于开发，不能作为独立验证。前九项冻结目标为双通道 RMS 小于 10 PCM、近端投影介于 0.9 与 1.1 之间。完全相同的两条路径仍无法提供分离依据。

|阶段|变化|观测|
|---|---|---|
|H108|条件良好的直达路径在安静尾段继续递推，避免切回仅处理重叠样点的投影|40 个缺口回放中误差超过 10 PCM 的数量由 17 降到 0，晚起声 RMS 从 86.01 降到 39.03|
|L108|初始方向不可用时，在回声对齐差分信号中搜索与路径极性相符的自相关峰|晚起声 RMS 降到 7.36，投影从 0.475 升至 0.957|
|F108|用首跳仍有参考的前缀估计相邻两点的插值权重，逐行投影求解当前跳内的近端信号|半采样 RMS 从 21.02 降到 5.75，投影从 0.622 升至 0.931|
|Z108|将分数估计限制在回声相对时差超过四点的区间|前九个样例达到门槛，完全同增益同时差仍有 1490.39 PCM 残差|

右声道暂存消除回声后的方程右侧，左声道暂存近端估计。每个方程仅涉及三个样点，固定 12 轮。估计只使用当前及历史跳，前缀一致性检查通过。方向一旦确认即在本次缺口内沿用，无法追踪中途换向。低幅度尾部沿用有界递推的零初值，帧边界未配对样点可能损失近端信息。

## 数据角色与风险

沿用同一批已核验训练录音与合成回声，四名说话人、索引 5、峰值 80 PCM、右声道延后一点、参考缺失 16 跳。只评估目标与双通道残差的差值。17 段误差下降、23 段不变。中位数 7.14 → 4.86，最大值 273.98 → 8.91 PCM。主机与 ARM 仿真逐段 RMS 一致。该组没有替代原有 160 窗口或独立实录。

冻结后另测 8 组时差，其中 6 组满足相同的 RMS 和投影条件。晚起声加半采样时差仍为 18.26 PCM、投影 0.631，跳间从 +1 改为 −2 点仍为 26.02 PCM、投影 0.708。证据内 extra.probe 的三个参数依次为 Z107、Z108、消毒器构建的 echo_run 路径。

固定合成单路径缺失窗从 10.56 提高到 67.78 dB。该值包含未配对边界的零初始化效应，仅适用于此纯回声输入。恢复段保持 28.82 dB。持续运动仍为 8.50 dB。ARM 仿真状态申请量为 654136 / 654152 字节，各增加 8 字节。两次实机连接均返回 No route to host。未取得真实分数时差分支的 CPU、最坏时延或百倍加速证据。

## 复现

主机、ARM 仿真及 ASan/UBSan 各 8/8，原 18 项外部合成对照均通过。两种主机模式各 35/35 扩展通过，原录音开发窗口各 134/160，输出摘要不变。新增测试在旧库失败。MDF 与 NLMS 各 66/66，三种固定配置各 10/10。

在仓库根目录运行，FSDD 指向已验证的开发压缩包。仿真按上轮工具链和证据中 arm_extra 构建，运行诊断时追加 --emulator。方向工具沿用前轮的字段划分，判定时按本轮角色和门槛汇总。

```sh
rtk proxy cmake -S research/acoustic_lab -B build/acoustic/chain108/Z108 -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON -DACOUSTIC_PROJECT=ON -DACOUSTIC_HOLD=ON -DACOUSTIC_RELOCK=ON -DACOUSTIC_ONSET=ON -DACOUSTIC_GAP_PAIR=ON -DACOUSTIC_BAND_TRACK=ON -DACOUSTIC_GAP_LEVEL=ON -DACOUSTIC_GAP_NEAR=ON -DACOUSTIC_RECENT=ON -DACOUSTIC_GAP_ANGLE=ON -DACOUSTIC_GAP_TRACK=ON
rtk proxy cmake --build build/acoustic/chain108/Z108 -j 4
rtk proxy cmake -E chdir build/acoustic/chain108/Z108 ctest --output-on-failure
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.gap_motion build/acoustic/chain108/Z108 --directions
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.gap_motion build/acoustic/chain108/Z108 --speech-gap "$FSDD"
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/acoustic/chain108/Z108 docs/research/frontend-evolution-v1/FE_F10_484.results.json --extended
```

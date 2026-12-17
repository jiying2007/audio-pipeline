# FE-CHAIN-111 弱起声频带恢复与输出能量约束

[上轮基线](CHAIN110.zh-CN.md) · [各轮假设、反例与完整结果](chain111.json) · [数据许可和资源口径](README.zh-CN.md)

保留 L111a 为可选研究配置。两种模式各从 136/160 提高到 137/160，仍有 23 个失败窗口。训练说话人四名，仅索引 5。该组参与选择，不能据此推断独立录音表现。

## 诊断与选择

上轮 24 个失败窗口中，从起声点取 1280 个采样点，加 Hann 窗计算谱能量。1.25 至 3 kHz 在目标和背景中平均各占 10.63% 和 2.69%。这仅支持研究频带恢复。按未改动的 160 窗口、18 和 35 项标准分步验证，保留失败。35 项用于淘汰候选，经过多次复测，不作盲测。

|配置|单模式开发通过数|判定|
|---|---:|---|
|R111a/b/c|137/140/140|对干湿差减去 9、17、13 点均值，权重 0.5|
|R111d|141|13 点、权重 0.65。重复宽带背景的基础模式投影从 0.394 升到 0.800，否决|
|Z111|141|加入一阶差分功率保护。重复宽带测试恢复原输出，但扩展两种模式各失败 5 项，粉红噪声增加 0.25 至 0.42 dB|
|E111|135|逐跳限制能量，扩展通过，130 和 136 号新增增益损失，否决|
|N111a/b/c|136|按第 40 至 95 频点相对历史的 2、1.75、2.5 倍门槛启用 Z111，无净收益|
|P111a/b/c|141|改用三点平滑减去十三点均值，限制混合权重。三个输出摘要相同，P111a 扩展各失败 3 项|
|L111a/b/c|137|仅在起声分数超过 −1、−0.5、−1.5 时进行 E111 能量重分配。按开发结果并列取首项，冻结 L111a 后复验|

L111a 使用缓冲跳内边缘延拓和六点循环历史，无新增帧延迟。干声一阶差分功率与总功率之比从 0.25 到 0.75 时逐渐关闭恢复。若重分配后能量超过原输出，按平方根比例缩小并向零取整，原保护器仍用未修改的输出能量更新历史。第 156 号起声投影从 0.95378 升到 0.96442，第 46 号通过增益项但仍未通过起声项。剩余失败涉及起声 19、增益 10、SI-SDR 2，存在重叠。

六个合成种子、两种模式共 2688 跳，94 跳输出改变，零跳超过同输入基线能量。另测三组白噪声、粉红噪声和单音混合，末 25600 样点功率均未升高。新增宽带测试链接 R111d 时失败。能量约束本身不证明可懂度或主观音质改善。

## ARMv7 资源与边界

独立比较基于 Z110 的 NEON 逆变换融合。基础 CPU 均值从 0.46952 降至 0.46287 秒，空间从 0.47113 升至 0.47414 秒，未满足两种模式同时改善的条件，已撤回。

L111a 使用原半块路径，每模式两次合成 160 跳，nice 19，每次上限 30 秒。连续运行基础和空间 CPU 均值为 0.48075 和 0.48030 秒，按历史分母为 23.12 和 22.98 倍。状态 654144 和 654160 字节。定时运行共 460 个稳态跳，线程最长 4.61 ms，响应最长 19.20 ms，处理墙钟超期 1 次。负载和频率未锁定。设备运行的是合成基准，未证明弱语音激活时的最坏时延。临时制品已核对摘要后回收。

## 复现

从仓库根目录设置 FSDD 指向核验的开发压缩包。交叉构建沿用上轮工具链与证据中的 arm_extra。diagnostic 中 band_probe 接收压缩包路径，energy_probe 和 noise_probe 依次接收 Z110 和候选构建目录。broadband_probe 的记录顺序为 Z110、R111d、Z111。

```sh
rtk proxy cmake -S research/acoustic_lab -B build/acoustic/chain111/L111a -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON -DACOUSTIC_PROJECT=ON -DACOUSTIC_HOLD=ON -DACOUSTIC_RELOCK=ON -DACOUSTIC_ONSET=ON -DACOUSTIC_GAP_PAIR=ON -DACOUSTIC_BAND_TRACK=ON -DACOUSTIC_GAP_LEVEL=ON -DACOUSTIC_GAP_NEAR=ON -DACOUSTIC_RECENT=ON -DACOUSTIC_GAP_ANGLE=ON -DACOUSTIC_GAP_TRACK=ON -DACOUSTIC_GAP_REFRESH=ON -DACOUSTIC_EVIDENCE=ON -DACOUSTIC_FAST_TRACK=ON -DACOUSTIC_DETAIL=ON
rtk proxy cmake --build build/acoustic/chain111/L111a -j 5
rtk proxy cmake -E chdir build/acoustic/chain111/L111a ctest --output-on-failure
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/acoustic/chain111/L111a "$FSDD"
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/acoustic/chain111/L111a "$FSDD" --mode spatial
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/acoustic/chain111/L111a docs/research/frontend-evolution-v1/FE_F10_484.results.json --extended
```

两项起声检查均返回 1。主机、消毒器、ARM 仿真各 8/8 和两模式各 18 项通过，主机扩展各 35/35。方向 9+8 项和缺口录音 40 段维持通过。运动仿真 9.62 dB。MDF 和 NLMS 各 66/66，三种研究配置各 10/10。

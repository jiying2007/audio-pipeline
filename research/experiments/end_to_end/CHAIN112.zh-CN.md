# FE-CHAIN-112 双麦整链等输出计算优化

[基线与数据角色](CHAIN111.zh-CN.md) · [实验输入、原始数值和程序摘要](chain112.json) · [历史分母](README.zh-CN.md)

保留可选组合 Z112，ARM 构建为 A112arm。原默认配置不变。只在已运行的样本中验证输出一致。滚动均值的浮点加法顺序有变化，不能推广为任意输入上的数学等价。

## 同机交叉实验

基于上轮 Larm 各自增加一个开关。每份程序处理 160 跳，nice 19，每次上限 30 秒。首次两轮差异较小且存在反向结果，按计划将全部单项复测至每模式四轮。表内为连续回放进程 CPU 秒均值。

|开关|实现|基础|空间|
|---|---|---:|---:|
|Larm|原半块路径|0.48049|0.48461|
|DRY_SKIP|输出等于缓冲干声时只更新能量历史，单位增益时直接复制|0.47432|0.47114|
|PLANAR|在已有 NEON 缓冲区内分开实部、虚部和对应旋转因子，保持蝶形运算顺序|0.44551|0.44798|
|ROLLING|复用已有的量化历史增量均值和交错重算|0.47111|0.47426|

各开关都在两个模式降低平均开销。组合冻结后另做两轮交替对照。第一次组合测试的设备路径拼写有误，首个对照值单独作废，核验程序摘要后重跑整组。每份程序均接受 160 次滤波更新，校验值均为 3553831057。

|连续回放|同批 Larm|A112arm|CPU 降幅|历史倍率|
|---|---:|---:|---:|---:|
|基础|0.49853|0.42396|14.96%|26.21×|
|空间|0.47964|0.42855|10.65%|25.76×|

每实例增加 2056 字节，基础和空间状态分别为 656200、656216 字节。分项程序另测两轮，按两模式合计 640 跳的线程 CPU 均值，回声 2110 → 1867 μs，频谱 351 → 345 μs，保护 509 → 325 μs。包装计时含额外调用开销。回声仍占候选三项总和约 74%，单项已超出整链百倍预算。频谱和保护合计约 671 μs，后续也要分别优化。

按计划释放计算的响应超期由 15/460 降至 10/460，其中处理墙钟超期 7 次、等待与处理叠加 3 次。线程最大从 4.74 降至 4.58 ms，最大响应从 22.71 升至 28.28 ms。未锁频、未固定系统负载，短测无法判定最坏时延改善。实机仅合成输入，临时程序均按 SHA 校验后回收。

## 输出与回归

- 512 跳混合静音、参考切换、双讲和大幅输入。主机与 ARM 仿真各自比较前后版本，回声双通道浮点残差、两模式保护和整链输出均无字节差异。主机和 ARM 相互比较的原八场景 PCM 最大相差 1。
- 仍只用四名训练说话人索引 5。两个模式各 137/160，输出摘要与上轮相同。另在 ARM 仿真比较 26、46、106、125、136、156 号，12 份输出逐样点一致。起声检查继续返回 1。无独立语音或替代资格结论。
- 相对 Z110 的能量复验覆盖 2688 跳，94 跳变化，无超限。方向 9+8 项和缺口 40 段保持通过。运动后段仍为 9.62 dB。完全同增益同时差的反例继续保留。
- 主机、ARM 仿真和 ASan/UBSan 各 8/8，双模式 18 项合成对照通过，主机扩展各 35/35。单开 DRY_SKIP 严格告警构建 8/8，缺少 VECTOR 的 PLANAR 配置按预期拒绝。MDF、NLMS 各 66/66，三种固定研究配置各 10/10。

## 复现

在仓库根目录执行。ARM 沿用上轮工具链并加 JSON 中的 arm_extra。diagnostics.compare 的参数依次为 host 或仿真器、旧版构建目录、一个或多个新版目录。speech_probe 的参数为已核验的训练压缩包、仿真器、旧版目录、新版目录。cap_probe 的基准目录为 Z110。设备分别运行 partition、stages、paced 加模式后缀。

```sh
rtk proxy cmake -S research/acoustic_lab -B build/acoustic/chain112/Z112 -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON -DACOUSTIC_PROJECT=ON -DACOUSTIC_HOLD=ON -DACOUSTIC_RELOCK=ON -DACOUSTIC_ONSET=ON -DACOUSTIC_GAP_PAIR=ON -DACOUSTIC_BAND_TRACK=ON -DACOUSTIC_GAP_LEVEL=ON -DACOUSTIC_GAP_NEAR=ON -DACOUSTIC_RECENT=ON -DACOUSTIC_GAP_ANGLE=ON -DACOUSTIC_GAP_TRACK=ON -DACOUSTIC_GAP_REFRESH=ON -DACOUSTIC_EVIDENCE=ON -DACOUSTIC_FAST_TRACK=ON -DACOUSTIC_DETAIL=ON -DACOUSTIC_ROLLING=ON -DACOUSTIC_DRY_SKIP=ON
rtk proxy cmake --build build/acoustic/chain112/Z112 -j 5
rtk proxy cmake -E chdir build/acoustic/chain112/Z112 ctest --output-on-failure
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/acoustic/chain112/Z112 "$FSDD"
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/acoustic/chain112/Z112 "$FSDD" --mode spatial
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/acoustic/chain112/Z112 docs/research/frontend-evolution-v1/FE_F10_484.results.json --extended
```

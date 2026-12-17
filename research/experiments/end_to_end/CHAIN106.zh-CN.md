# FE-CHAIN-106 参考缺失时的弱双讲与动态路径

以[第 105 轮 G3](CHAIN105.zh-CN.md)为基线，保留 WA 与 D3 的组合 Z106 作研究候选。[冻结方案、二进制与源码摘要、反例和结果](chain106.json)。开关默认关闭。居中近端和直达路径是分离算法的重要假设。

## 缺口反例与边界

|开发探针|G3|Z106|
|---|---:|---:|
|10501 全缺失窗双讲误差 RMS，PCM|1523.69|8.39|
|10502 全缺失窗双讲误差 RMS，PCM|1505.41|6.53|
|两例去掉首跳的近端投影|1.262 / −0.364|0.941 / 0.963|
|同方向低幅度源投影|0.060 / 0.031|1.000 / 1.000|
|固定单路径缺失窗与恢复段，dB|10.56 / 28.82|10.56 / 28.82|
|双反射整段 484 / 485，dB|31.61 / 31.76|31.61 / 31.76|

同方向探针将原双通道信号同时缩至 1/16，模拟播放停止后出现具有相同相对增益和时差的弱源。它仅验证低幅度误伤风险。强同向声源仍可能与回声无法区分。全缺失窗目标是居中整数随机信号。投影是含残余回声的输出对目标的回归系数，可能为负或大于 1，须结合误差判读。

W1 对照近期参考功率拒绝弱信号。W2 以双路直达路径较小与较大增益之比 q 做跳内递推，假设两路近端相同，由弱通道减去 q 乘以对应强通道的回声估计。按时差符号决定遍历方向，只使用当前完整跳。比值绝对值超过 0.85、时差为零或匹配误差过大时退出。没有匹配样本的边界以零初始化，短跳投影会有损失。

W2 同时限制多反射路径时，484 / 485 降至 31.05 / 31.17 dB，W3 三跳平滑后为 31.49 / 31.64 dB，均未满足本轮无损要求。WA 将新能量约束限定在直达路径，保留原多反射策略。因此多反射下的同向弱声保护仍未解决。

选定后补测交换强弱通道和时差方向，误差为 6.16、8.32 PCM。增益接近或时差为零时保持原输出，误差仍为 1633、1348 PCM。人为让近端右声道延后一个采样点时，误差为 40.72 PCM，投影仅 **0.471**。这些反例阻止将该候选推广到任意声源方向。

## 动态跟踪与资源

D1 在宽带输入和误差较大时停用过期历史更新，两个动态房间有收益，但密集路径从 57.76 降至 57.41 dB。D2 要求持续四倍分区数的失配，慢变化样例从 9.56 降至 9.47 dB。D3 在低误差时逐步减少计数，冻结时清零。两组动态开发样例分别从 6.12 / 9.56 提高到 6.54 / 9.71 dB。固定跟踪压力仅用于复验，持续移动后段由 8.19 提高到 8.50 dB，静态、突变后段及弱近端投影保持不变。突变前五跳仍为 0 dB。

用两个构建各自的宏，以 GCC --coverage -O0 编译 echo.c，单次运行下方 --transfer 命令并用 gcov -t 核对两处 train_block 调用。包括前缀回放，当前更新均为 2234 次，延迟更新从 698 次降至 548 次，总次数减少约 5.1%。覆盖率构建与发布优化级别的探针数值一致。未测算加速倍数。ARM 仿真申请状态 654120 / 654136 字节，各增加 24 字节。真实设备两次连接均为 No route to host。

## 复现

主机、ARM 仿真和 ASan/UBSan 各 8/8，18 项合成对照均通过。主机两种模式各通过 35 项扩展，语音开发仍为 134/160，输出摘要不变。MDF 和 NLMS 各 66/66，三种固定配置各 10/10。新增同向弱声测试在 G3 上失败，在 Z106 上通过。

沿用[第 104 轮数据角色](CHAIN104.zh-CN.md)。在仓库根目录执行。ARM 使用同一组实验开关及证据内的 arm_extra，仿真时追加 --emulator。counterexample.probe 接收基线和候选两个 echo_run 路径，返回五个补充样例的 RMS 和投影。

```sh
rtk proxy cmake -S research/acoustic_lab -B build/acoustic/chain106/Z106 -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON -DACOUSTIC_PROJECT=ON -DACOUSTIC_HOLD=ON -DACOUSTIC_RELOCK=ON -DACOUSTIC_ONSET=ON -DACOUSTIC_GAP_PAIR=ON -DACOUSTIC_BAND_TRACK=ON -DACOUSTIC_GAP_LEVEL=ON -DACOUSTIC_GAP_NEAR=ON -DACOUSTIC_RECENT=ON
rtk proxy cmake --build build/acoustic/chain106/Z106 -j 4
rtk proxy cmake -E chdir build/acoustic/chain106/Z106 ctest --output-on-failure
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.gap_motion build/acoustic/chain106/Z106
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.gap_motion build/acoustic/chain106/Z106 --transfer
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/acoustic/chain106/Z106 docs/research/frontend-evolution-v1/FE_F10_484.results.json --extended
```

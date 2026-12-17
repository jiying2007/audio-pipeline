# FE-CHAIN-105 参考缺失保护与双麦分频估计

基线为[第 104 轮 R](CHAIN104.zh-CN.md)。[冻结假设、源码摘要、失败记录与复测结果](chain105.json)。两个研究开关默认关闭。数据仅为合成开发回放与此前四名训练说话人的开发窗口，未使用独立盲测选参。

## 缺失与恢复分开评价

|指标，dB|R|最终 G3|
|---|---:|---:|
|固定单路径缺失窗，10240 至 14080 点|0.13|10.56|
|固定单路径恢复段，14080 点至结束|18.08|28.82|
|双反射整链 484，3 至 7 秒|8.70|31.61|
|双反射整链 485，3 至 7 秒|8.66|31.76|

单路径为双通道回声残差，双反射为包含正常播放和缺失段的整链单声道窗口。两者不可互换。G1 只在全零参考时，用两个已验证直达路径的相对延迟配对，投影去掉与已知增益一致的分量。G2 在恢复首跳再检查一次，处理延迟到达的残余。G2 与 M3 的组合记为 C。C 的双反射整段仍约 8.7 dB。G3 在 C 上增加两条反射路径的判断，仅在缺失前两路均通过验证、相对延迟一致、增益近似成比例时保留几何关系。

仅处理当前跳有对应样点的区间，时差非零且不超过半跳，最多连续 32 跳。逐跳检查匹配误差及剩余能量。估计不写回播放历史或滤波器训练。算法没有重建丢失的原始参考。真实静音与全零缺失仍不可区分，与回声几何关系完全一致的近端源可能被误伤。

增加弱声反例，在 484、485 的 7200 点缺失段向双麦同时加整数均匀噪声，范围为 −40 至 40。G3 与 C 在缺失窗内逐点相同。全段最大差约 0.51 PCM，出现在第 135 跳的另一个参考静音区间。两组新增单路径探针在同时有近端时残差误差仍达约 1524、1505 PCM，弱双讲缺口仍未解决。

## 分频跟踪

M1 依靠三频点共同功率与差分功率比，延迟或前缀检查失败，且两组电机噪声抑制降至 11.61、12.32 dB，淘汰。M2 等待前一跳就绪，要求至少两个间距超过四个频点的频带同时达到 20 倍功率比。M3 在通过该条件后，按 4 至 12 倍功率比逐频点恢复增益。保留 0.9 历史权重，利用逆变换前暂时空闲的负频率空间存放增益。

|固定开发输入|R|M2|M3 与 G3|
|---|---:|---:|---:|
|10501 谐波目标 SI-SDR，dB|−4.43|−0.33|3.56|
|10502 谐波目标 SI-SDR，dB|−9.11|−1.15|3.60|
|10501 纯噪声衰减，dB|32.04|32.04|32.04|
|10502 纯噪声衰减，dB|32.03|32.03|32.03|

探针使用时变独立噪声、相位变化的干扰音与居中合成谐波，仅评价频谱模块。真实运动噪声、偏轴人声和频响失配尚待验证。持续变化的回声路径是另一项测试，后段仍为 8.19 dB。

## 复现与边界

G3 保留为研究候选。两模式各自通过 18 项外部合成对照和 35 项主机扩展。18 项在 ARM 仿真与消毒器下复测通过。主机录音开发窗口各为 134/160，输出摘要与 R 相同，保留 26 个失败。固定数值回放跨架构最大差 1 PCM。MDF 与 NLMS 各 66/66，三种固定配置各 10/10。

在仓库根目录执行。以第 104 轮相同构建去掉最后两个选项作为 R。按[上轮命令](CHAIN104.zh-CN.md)复跑 chain_compare 和 onset_trace，构建目录改为下方 G3。ARM 静态构建沿用上轮 GCC 6.3.1 和 NEON 配置，gap_motion 可追加 --emulator。独立探针核对输出长度、前缀和启动延迟。

```sh
rtk proxy cmake -S research/acoustic_lab -B build/acoustic/chain105/G3 -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON -DACOUSTIC_PROJECT=ON -DACOUSTIC_HOLD=ON -DACOUSTIC_RELOCK=ON -DACOUSTIC_ONSET=ON -DACOUSTIC_GAP_PAIR=ON -DACOUSTIC_BAND_TRACK=ON
rtk proxy cmake --build build/acoustic/chain105/G3 -j 4
rtk proxy cmake -E chdir build/acoustic/chain105/G3 ctest --output-on-failure
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.gap_motion build/acoustic/chain105/G3
```

主机、ARM 仿真、ASan/UBSan 各 8/8，新增两个测试在上轮库上分别失败。ARM 仿真基础和空间模式的状态申请量为 654096 与 654112 字节。两次连接实机返回 No route to host。本轮设备耗时、峰值、功耗与百倍目标均未取得新证据。

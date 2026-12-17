# FE-CHAIN-107 参考缺失时的偏轴近端保护

保留 Z107 作研究候选，默认关闭。[前轮反例](CHAIN106.zh-CN.md) · [输入、源码摘要、试验路径与失败明细](chain107.json) · [开发语音许可](README.zh-CN.md)

## 冻结反例与判定

五个原合成样例要求双通道残差相对目标的 RMS 小于 10 PCM，目标投影在 0.9 至 1.1 之间。投影为输出与目标的内积除以目标能量，不表示可懂度。各行均只在参考缺失窗口计分。

|种子与条件|Z106 RMS|Z107 RMS|Z106 投影|Z107 投影|
|---|---:|---:|---:|---:|
|16011 强弱通道交换|6.16|6.16|0.969|0.969|
|16012 时差方向改变|8.32|8.32|0.943|0.943|
|16013 两路增益接近|1633.22|3.87|1.677|0.982|
|16014 回声时差为零、增益不同|1348.22|1.00|1.358|1.000|
|16015 近端右声道晚一个采样点|40.72|8.89|0.471|0.936|

A107 在首个全零参考跳内，先找两条已验证直达路径仍指向已知播放历史的共同区间。至少 32 点时，在一阶差分上搜索 ±3 点的时差。归一化相关超过 0.90，且比次峰高出 0.10 才确认。跳内递推同时考虑回声与近端的时差，并分别恢复两个通道。无可靠提示时沿用原居中假设。

B107 只在提示可靠时放开高增益比限制，16013 的 RMS 仍达 14.76。B2107 对居中且增益接近的情况，在各条递推序列内去掉未知初值的几何衰减分量，按最小能量确定边界。Z107 在两时差均为零时再检查增益差，仅当增益比 q 满足 |1−q| ≥ 0.25 时用代数消元。所有计算使用当前完整跳及此前缓存。开关依赖 GAP_NEAR，未修改基线默认值。

## 冻结后补测

额外 −2 和 +3 个采样点的样例投影分别为 0.929 和 0.927，RMS 分别为 9.34 与 9.32。延迟两跳起声时投影为 0.475，线性插值半采样时差为 0.622。相同时差、相同增益下没有独立分离信息，继续沿用原输出，RMS 为 1490.39。后面三例均未解决。

单独取四名训练说话人、索引 5 的 40 段已核验录音，按峰值 80 PCM、右声道延迟一点与合成回声混合。16 跳缺口从语音绝对峰值之前 24 点开始。Z107 的 RMS 中位数由 8.60 降到 7.14，32 段下降、8 段相同。17 段仍超过 10，最差 273.98。这是固定峰值位置的开发诊断，无独立泛化结论，不加入原 160 窗口分母。

主机与 ARM 仿真、ASan/UBSan 各 8/8，原 18 项外部合成对照通过。主机两模式各 35/35 内部扩展，原录音开发仍 134/160 且输出摘要与前轮一致。MDF 与 NLMS 各 66/66，固定配置各 10/10。新增测试用旧库会失败。固定动态压力后段 8.50 dB。ARM 仿真两模式申请状态 654128 和 654144 字节，各增加 8 字节。两次设备连接均返回 No route to host，无真机耗时与百倍目标新证据。

## 复现

从仓库根目录运行。FSDD 使用已核验的开发压缩包，仿真按前轮 ARM 参数编译并对工具追加 --emulator。方向诊断只输出观测值，判定需按上表与原门槛逐项核对。证据中 screen 每行依次为 RMS、投影。

```sh
rtk proxy cmake -S research/acoustic_lab -B build/acoustic/chain107/Z107 -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON -DACOUSTIC_PROJECT=ON -DACOUSTIC_HOLD=ON -DACOUSTIC_RELOCK=ON -DACOUSTIC_ONSET=ON -DACOUSTIC_GAP_PAIR=ON -DACOUSTIC_BAND_TRACK=ON -DACOUSTIC_GAP_LEVEL=ON -DACOUSTIC_GAP_NEAR=ON -DACOUSTIC_RECENT=ON -DACOUSTIC_GAP_ANGLE=ON
rtk proxy cmake --build build/acoustic/chain107/Z107 -j 4
rtk proxy cmake -E chdir build/acoustic/chain107/Z107 ctest --output-on-failure
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.gap_motion build/acoustic/chain107/Z107 --directions
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.gap_motion build/acoustic/chain107/Z107 --speech-gap "$FSDD"
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.gap_motion build/acoustic/chain107/Z107 --transfer
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/acoustic/chain107/Z107 docs/research/frontend-evolution-v1/FE_F10_484.results.json --extended
```

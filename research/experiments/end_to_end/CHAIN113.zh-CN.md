# FE-CHAIN-113 分区变换与运动双讲

[基线](CHAIN112.zh-CN.md) · [冻结方案、生成代码与逐项数据](chain113.json) · [数据许可与 CPU 分母](README.zh-CN.md)

A113arm 为保留的计算优化候选。B113 和对应的 Barm 为独立的频谱实验，出现较大单条退化，默认关闭。两项均无产品替代结论。

## 计算实验

同机 ARMv7 合成输入，每次 160 跳，nice 19、30 秒上限。每模式四轮，交替反向。表内为 CPU 秒均值。所有单项通过 512 跳混合输入的 5 项字节对照。

|实验|基础|空间|判断|
|---|---:|---:|---|
|第一组 A112arm|0.41973|0.42561|对照|
|直接从实虚平面累加梯度|0.42835|0.42966|省去写回 delta 仍变慢，撤回|
|缓存参考功率|0.43425|0.43750|复用 denom 多余空间保存每个环形槽的 norm2，仍变慢，撤回|
|第二组 A112arm|0.42865|0.42635|对照|
|固定变换长度|0.41189|0.41756|两模式中较小的相对收益为 2.06%，保留|
|强制内联|0.41459|0.42060|较小收益 1.35%，撤回|

原工具链在 vector_block 逆变换输出循环中生成两处双精度除法。所有调用均处理 2 × 256 个样点。使编译器在函数内看到该长度，避免依赖内联决定。未改变更新次数、功率门槛或参与计算的频点。

冻结后另做两轮交叉确认。基础 CPU 从 0.43213 降至 0.40680 秒，空间从 0.42538 降至 0.40973 秒。相对历史分母分别为 27.32×、26.94×。分项程序每跳回声均值 1921 → 1814 μs，频谱 356 → 350 μs，保护 333 → 336 μs。状态仍为 656200 和 656216 字节。定时回放中两模式累计响应超期从 24/460 降至 9/460，最大响应 41.72 → 23.54 ms，线程计算最大 4.87 → 4.18 ms。未锁频或固定负载，仍未达到 16 ms 零超期和百倍要求。设备临时文件已核验回收。

## 运动双讲定位

四名已核验训练说话人索引 5，40 条语音各叠加两种幅度。每十条共用一组连续变化的模拟房间。每条做同参考、同回声的无语音配对，扣除各级延迟。配对投影从含语音输出减去无语音输出后计算，仍包含非线性相互作用。SI-SDR 直接评价混合处理后的输出。使用同一批语音更换房间，不能视为独立说话人验证。

弱声峰值 800 时，开发组的近端配对投影中位数在双通道回声残差均值、频谱输出和最终输出依次为 0.985、0.270、0.270。原算法对比度需超过 20 才按两个间隔超过四个频点的峰触发。分别试 12、8、6，保持逐频点增益公式。门槛 6 将弱声投影提高到 0.620，但两模式在 484 和 485 的电机残差检查均失败。该版本否决。

B113 仅在双麦差分与共同分量功率比处于 0.25 至 4 时提前触发，其余沿用 20。额外房间 11501 至 11504 在 B113 冻结后使用，未继续选参。

|输入和峰值|配对投影中位数，旧 → 新|SI-SDR 中位数 dB，旧 → 新|
|---|---:|---:|
|开发 800|0.270 → 0.560|−6.57 → −4.71|
|开发 4000|0.897 → 0.899|3.13 → 3.13|
|额外房间 800|0.167 → 0.455|−7.64 → −6.21|
|额外房间 4000|0.906 → 0.909|2.78 → 2.83|

两组弱声各有 7 条 SI-SDR 下降超过百万分之一 dB。最差均为摘要前缀 58cdf40d 的第 26 行，分别下降 7.22 和 12.24 dB。额外房间中该条投影提高到 0.085，但原始输出的失真加重。仍需区分目标语音和共同残余回声。独立短测 Barm 的定时响应超期 7/460。该设备输入仅为合成性能基准，未采集现场声音，也不据此排序声学版本。

## 验证与复现

两项实验各自通过两模式 18 和 35 项对照，原起声各 137/160，输出摘要保持不变，起声命令仍返回 1。方向 9+8 和缺口 40 项复核针对未改动的回声模块。两组运动压力仿真后段均 9.62 dB。主机、ARM 仿真、消毒器各 8/8。弱谐波测试在原频谱库上失败，在 B113 上通过。MDF 与 NLMS 各 66/66，三种固定配置各 10/10。

在仓库根目录运行。基线主机构建去掉 EARLY_BAND。ARM 另用上轮工具链与 JSON 中 arm_extra。motion.probe 和 stage_probe 接收核验训练包路径和构建目录，替换起始种子 11301 可复测 11401、11501。各行依次为种子、录音摘要、峰值、混合投影、配对投影、SI-SDR 和输入摘要。room113 为开发基线，hold 为 11401 组，mix 后缀为起始种子。阶段脚本仅用于原始基线归因。

```sh
rtk proxy cmake -S research/acoustic_lab -B build/acoustic/chain113/B113 -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON -DACOUSTIC_PROJECT=ON -DACOUSTIC_HOLD=ON -DACOUSTIC_RELOCK=ON -DACOUSTIC_ONSET=ON -DACOUSTIC_GAP_PAIR=ON -DACOUSTIC_BAND_TRACK=ON -DACOUSTIC_GAP_LEVEL=ON -DACOUSTIC_GAP_NEAR=ON -DACOUSTIC_RECENT=ON -DACOUSTIC_GAP_ANGLE=ON -DACOUSTIC_GAP_TRACK=ON -DACOUSTIC_GAP_REFRESH=ON -DACOUSTIC_EVIDENCE=ON -DACOUSTIC_FAST_TRACK=ON -DACOUSTIC_DETAIL=ON -DACOUSTIC_ROLLING=ON -DACOUSTIC_DRY_SKIP=ON -DACOUSTIC_EARLY_BAND=ON
rtk proxy cmake --build build/acoustic/chain113/B113 -j 5
rtk proxy cmake -E chdir build/acoustic/chain113/B113 ctest --output-on-failure
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/acoustic/chain113/B113 "$FSDD"
rtk proxy python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/acoustic/chain113/B113 docs/research/frontend-evolution-v1/FE_F10_484.results.json --extended
```

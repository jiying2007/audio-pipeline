# FE-CHAIN-102 双麦整链复验

**保留 V 做下一轮研究对照。未达到全面替代或百倍目标。** [上轮基线与口径](README.zh-CN.md) · [逐帧摘要、冻结协议、源码身份、设备数据](chain102.json)

基于主线 34dd988d 加本地第 101 轮 D。研究开关默认关闭。内存分配和查询适用于所有构建。外部 A 为已核验的历史 ARM 库输出，18 例按输入摘要逐一对齐。历史自研对照有 35 个视图，另行判定。语音沿用[四人、索引 5 的开发许可与角色](README.zh-CN.md)，未使用封存评价集或独立现场录音。两种模式分开评测，同一信号不能重复计算样本量。

## 决策表

|版本|相对上一对照的变化|外部开发对照|内部扩展|语音开发视图|
|---|---|---:|---:|---:|
|D|前轮持续学习|18/18|24/35|129/160|
|T1|依据前级和输出能量的历史比值控制干声回混|18/18|24/35|130/160|
|S5|在 D 的分区实现上验证第二条独立反射路径|18/18|29/35|未单测|
|V|组合 T1、S5、启动空历史处理和活动检测|18/18|29/35|130/160|
|G1|在 V 上串入受控自动增益|18/18|未晋级|103/160|
|G2|正增益只混入八分之一，衰减及限幅保持原值|18/18|22/35|130/160|

G1、G2 均不作为默认推荐。G2 在内部扩展测试额外损失干净语音、元音、参考缺口和弱声视图。V 的剩余 6 项是 490 双讲，484 与 485 的路径切换及双讲，485 的弱近端。相同输入比较，484 双讲 SI-SDR 从 D 的 4.99 dB 提升至 V 的 15.13 dB，仍低于内部对照约 39.31 dB。弱近端 484 与 485 分别为 32.07 与 12.66 dB，跨输入差异很大。

## 单变量试验

- 起声。将两个麦克风的均值、频谱处理和最终输出按 0、256、512 点对齐。用独立频谱进程和保护进程串联逐样本核对零参考整链。D 的 160 个视图输出摘要复现，前级起声投影与历史基线最大绝对差约 0.00112。28 个起声失败视图中，末级只剩前级约 44%–88% 的投影。T1 使用约 32 跳的平滑功率比，只在已有衰减余量时增加低通回混。恢复视图 62，无新增失败项。V 剩余 30 个失败中 28 个为弱声，27 个涉及起声，13 个涉及增益，2 个涉及 SI-SDR，类别重叠。原始窗内的背景与语音相关，投影并非真实干声增益。
- 回声。S1 根据两个分离的峰做因果最小二乘拟合，以前一时刻系数预测，不回灌后台。S2 在置信度不足时保留旧支撑，未解决语音间歇问题。S3 在播放停顿期间保留旧预测，恢复连续参考后才更新拟合。S4 用 8 跳指数历史比较预测误差，避免逐跳切换。S5 允许经过验证的双路径估计继续与单路径估计竞争。当前仍保留逐通道能量保护和两次验证要求。八例主机与 ARM 仿真数值对照通过，持续移动路径后段约 8.19 dB，真实参考缺失窗只有约 0.128 dB。
- 缓存和同步。M1 在实例创建时按模式分配频域工作区，重置不重新分配。R1 仅在复位以来从未出现非零参考时跳过空预测，保持计数和更新相位。四场景、三种启动偏移、两种模式共 24 个回放对照输出完全相同。显式无效参考只按零参考推进，不提供时钟漂移估计、延迟校正或丢失内容恢复。
- 活动与增益。V 复用主库 VAD，仅观测，不修改 PCM。首轮探针在第 190 至 438 输出跳统计活动，两个纯回声样例均为 0/249，参考缺口各 34/249，路径切换分别 52/249 和 46/249。这些无近端样例仍有误报。AGC 的上调许可使用与输出对齐的两跳前播放状态，不能由活动判决单独证明有近端。V 与 G2 的主机、ARM 构建均通过八例回放，G2 也通过消毒器测试。
- 功能缺口。当前双麦分频抑噪与空间处理保留原实现，尚无独立风噪、偏轴、通道失配、机械运动盲测、新波束形成或长期真实对讲通过证据。后续应先隔离双讲期间的选路损失、参考恢复和活动误报，再独立评估增益。不能从合成 18 例推导现场替代能力。

## ARMv7 实机

每轮 160 跳，16 kHz 双麦，参考同步。稳定段每轮 115 跳，低优先级 nice 19，交替顺序和不同批次负载均未锁定。D 和 V 在同一批次，G2 独立测量。所有测量均使用合成信号，不含服务调度或真实声场验收。

|构建|基础 / 空间申请字节|基础 / 空间 CPU 秒均值|相对最初历史分母|稳定段连续超期合计|
|---|---:|---:|---:|---:|
|D|905704 / 905720|0.48318 / 0.49352|23.00 / 22.37 倍|1 / 4|
|V|652000 / 652016|0.50005 / 0.49189|22.22 / 22.44 倍|3 / 1|
|G2|652016 / 652032|0.49408 / 0.49933|22.49 / 22.10 倍|4 / 0|

按节拍测量时，V 四次运行共 19 次计划到返回超期，G2 共 12 次。线程计算峰值分别 4.99 和 5.26 ms。计算时间不能代替响应时限。相同计时输入下所有版本校验和均为 4260436181，每次更新 160 跳。保留原百倍上限 0.111128637 和 0.110377605 CPU 秒。未测功耗、温升和长稳。

## 复验

从仓库根目录使用独立目录，以下为 V。G2 另加 `-DACOUSTIC_LEVEL=ON -DACOUSTIC_SOFT_GAIN=ON`，G1 仅加 LEVEL。ARM 沿用前轮交叉工具链和 VECTOR，未启用停训。新增工具只读取本地授权的开发包，失败时返回 1 并输出 JSON。

```sh
cmake -S research/acoustic_lab -B build/chain-v -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_SCHEDULED=ON -DACOUSTIC_COMPACT=ON -DACOUSTIC_FINITE=ON -DACOUSTIC_PAIR=ON -DACOUSTIC_BALANCE=ON -DACOUSTIC_FREEZE=ON -DACOUSTIC_PATH_GUARD=ON -DACOUSTIC_TAIL_POWER=ON -DACOUSTIC_STEP_UP=ON -DACOUSTIC_DC_ONLY=ON -DACOUSTIC_BLOCK_CACHE=ON -DACOUSTIC_DIRECT=ON -DACOUSTIC_CONTINUITY=ON -DACOUSTIC_REPLAY=ON -DACOUSTIC_REPLAY_PERIOD=3 -DACOUSTIC_BOUND=ON -DACOUSTIC_CONDITION=ON -DACOUSTIC_INNOVATION=ON -DACOUSTIC_SHADOW=ON -DACOUSTIC_RESERVE=ON -DACOUSTIC_IDLE=ON -DACOUSTIC_ACTIVITY=ON
cmake --build build/chain-v -j 4
cmake -E chdir build/chain-v ctest --output-on-failure
python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/chain-v "$FSDD"
python3 -B -m tools.codex_assets.acoustic_lab.onset_trace build/chain-v "$FSDD" --mode spatial
python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/chain-v docs/research/frontend-evolution-v1/FE_F10_484.results.json
python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/chain-v docs/research/frontend-evolution-v1/FE_F10_484.results.json --extended
python3 -B -m tools.codex_assets.acoustic_lab.chain_compare build/chain-v docs/research/frontend-evolution-v1/FE_F10_484.results.json --development "$FSDD"
```

JSON 中 trace 的 gain 每个窗口依次为双麦均值、频谱输出、末级输出的投影。metrics 中 dev 系列的压缩行依次为 SI-SDR 或校正衰减、相对投影 dB 或空值、满幅样点数。各失败版本独立记录，不作为默认配置。

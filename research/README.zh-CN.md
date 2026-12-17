# 声学研究入口

[第 125 轮双讲分频恢复与 FFT 置换缓存](experiments/end_to_end/CHAIN125.zh-CN.md)

[第 124 轮弱声损伤定位与稳态统计更新](experiments/end_to_end/CHAIN124.zh-CN.md)

[第 123 轮噪声历史与时钟估计](experiments/end_to_end/CHAIN123.zh-CN.md)

[第 122 轮三跳语音检测、分区更新与参考时钟补偿](experiments/end_to_end/CHAIN122.zh-CN.md)

[第 121 轮播放参考按样点读取与弱声保真复测](experiments/end_to_end/CHAIN121.zh-CN.md)

[第 120 轮连续频带起声保护与延迟参考恢复](experiments/end_to_end/CHAIN120.zh-CN.md)

[第 119 轮已知丢帧恢复、调度诊断与第 118 轮计时勘误](experiments/end_to_end/CHAIN119.zh-CN.md)

[第 118 轮多延迟双讲保护与逐帧超期诊断](experiments/end_to_end/CHAIN118.zh-CN.md)

[第 117 轮双路混合、弱声释放与参考分帧](experiments/end_to_end/CHAIN117.zh-CN.md)

[第 116 轮分频更新、弱声释放与参考副本](experiments/end_to_end/CHAIN116.zh-CN.md)

[第 115 轮分区更新隔离与弱声保护](experiments/end_to_end/CHAIN115.zh-CN.md)

[第 114 轮运动双讲限幅和失败复测](experiments/end_to_end/CHAIN114.zh-CN.md)

[整链第 113 轮](experiments/end_to_end/CHAIN113.zh-CN.md)记录固定长度变换、运动双讲和单条退化风险。

[整链第 112 轮](experiments/end_to_end/CHAIN112.zh-CN.md)记录 NEON 数据布局、保护器优化和同机交叉复测。

[整链第 111 轮](experiments/end_to_end/CHAIN111.zh-CN.md)记录弱起声保护、背景噪声反例和逐跳能量约束。

[整链第 110 轮](experiments/end_to_end/CHAIN110.zh-CN.md)记录持续运动回声、弱语音负结果与实机超期分类。

[整链第 109 轮](experiments/end_to_end/CHAIN109.zh-CN.md)记录缺口内换向、弱起声与实机响应。

[整链第 108 轮](experiments/end_to_end/CHAIN108.zh-CN.md)记录晚起声、分数时差和训练录音配对复测。

[整链第 107 轮](experiments/end_to_end/CHAIN107.zh-CN.md)记录偏轴近端保护、退化路径和训练录音反例。

[整链第 106 轮](experiments/end_to_end/CHAIN106.zh-CN.md)记录弱双讲、动态路径和偏轴反例。

[整链第 105 轮](experiments/end_to_end/CHAIN105.zh-CN.md)记录参考缺失保护与时变噪声频带估计。

[整链第 104 轮](experiments/end_to_end/CHAIN104.zh-CN.md)记录弱声保护、配对诊断与跨架构复验。

[整链第 103 轮](experiments/end_to_end/CHAIN103.zh-CN.md)记录双讲保护、路径切换和设备超期。

[整链第 102 轮](experiments/end_to_end/CHAIN102.zh-CN.md)记录弱声逐帧归因、双路径回声预测、增益反例与设备成本。

[实验索引](experiments/registry.json)按研究问题组织协议、结果与摘要。每个方向的 profile 表示复验起点。具体单变量开关、输入、预算与失败条件以各实验协议为准。

| 方向 | 配置 | 证据与限制 |
| --- | --- | --- |
| [整链功能与百倍复核](experiments/end_to_end/README.zh-CN.md) | partitioned | 双基线、语音起声、切换保护和实机成本，未达替代条件 |
| [前端与语音保护](experiments/frontend/PROTOCOL.zh-CN.md) | reference | 合成输入对照，不能替代独立语音评价 |
| [回声估计](experiments/echo/ECHO_RESULTS.zh-CN.md) | reference | 保留初始版本和残差分析 |
| [计算成本](experiments/performance/ARM_COST.zh-CN.md) | reference | 区分主机、实机及分帧调度结果 |
| [分区更新](experiments/partitioned/PARTITION_RESULTS.zh-CN.md) | partitioned | 候选配置，保留各项消融与否决记录 |
| [吞吐与压力测试](experiments/throughput/HUNDRED_RESULTS.zh-CN.md) | throughput | 未达到百倍，存在质量回退，禁止作为默认基线 |

## 从仓库根目录复验

使用 CMake 3.16 以上、GCC、Python 3.8 以上。数值对照另需 NumPy。每种配置单独使用构建目录。

```sh
cmake -S research -B build/research/reference -DCMAKE_BUILD_TYPE=Release -DACOUSTIC_PROFILE=reference
cmake --build build/research/reference -j 4
cmake -E chdir build/research/reference ctest --output-on-failure
python3 -B -m tools.codex_assets.acoustic_lab.check_registry --dry-run
```

替换命令中全部 reference 可复验另两种配置。CMake 3.20 以上也可在本目录执行 `cmake --preset partitioned`。ARM NEON 仅在匹配的交叉编译环境中为分区或吞吐配置增加 `-DACOUSTIC_VECTOR=ON`。运行时仍须显式选择 `partitioned`。单变量对照用[独立工程](acoustic_lab/README.zh-CN.md)和独立构建目录，避免旧缓存改变固定配置。

## 路径迁移与证据维护

原平铺目录 `acoustic_lab/` 中的头文件移至 `include/`，冻结权重移至 `models/`，实现按 core、echo、speech、noise 分入 `src/`。回放、计时和测试分别在 `tools/`、`benchmarks/`、`tests/`。原协议与结果按上表归入 `experiments/<方向>/`。Python 复验入口统一在 [工具目录](../tools/codex_assets/acoustic_lab/)。

[历史研究导航](../docs/RESEARCH_HISTORY.zh-CN.md)保留原批次。第 538 批清单绑定的回放源码、头文件及工具保持原路径。当前模型沿用合成训练权重，独立编译，校验时核对两份摘要和去除符号前缀差异后的参数。修改模型应登记新身份，保留旧证据。

新增实验先冻结协议、数据用途、预算和验收条件，再登记结果路径及 SHA256。失败与反例同样登记。校验器检查重复、遗漏、链接、路径越界、摘要与历史依赖。编译产物、原始录音与临时测量文件不进索引。

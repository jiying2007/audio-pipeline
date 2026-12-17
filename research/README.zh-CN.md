# 声学研究入口

[实验索引](experiments/registry.json)按研究问题组织协议、结果与摘要。每个方向的 profile 表示复验起点。具体单变量开关、输入、预算与失败条件以各实验协议为准。

| 方向 | 配置 | 证据与限制 |
| --- | --- | --- |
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

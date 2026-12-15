# F10 第 484 至 490 批双麦同源对照

**结论为不采用。** 第 488 批在简单合成输入上超过 A，但第 489 批 F10 开发录音四组均未通过。不得用合成结果替代实录结果。以下基线 A 是 GROS F10 的既有 ARM 库在 QEMU 中的 SEVC 处理结果，未确认其与设备在跑版本一致。候选是独立研究程序，未切换产品路径，不包含产品 VAD、QIVW 或完整增益管理。

## 实录结果

[第 489 批合同](FE_F10_489_PLAN.zh-CN.md) · [逐例记录](FE_F10_489.results.json)

16 组 35 mm 双麦开发录音，七项摘要逐组匹配。原始双麦和 ref_raw 第一路从头送入两臂，补偿 256 样点。下表均为 488 减 A，单位 dB。背景和远端列已扣除同状态的近端单讲电平差，越低越好。

|转速和状态|近端单讲原始差|背景相对差|远端参考相关相对差|
|---|---:|---:|---:|
|240 静止|+2.69|+11.14|+20.51|
|240 运动|+4.29|+11.86|+21.91|
|480 静止|+1.80|+12.11|+20.45|
|480 运动|+3.38|+10.56|+21.93|

候选计分窗口无满幅样点。参考相关值是 ±64 ms 内的最大相关投影，不能解释为真实 ERLE。不同场景没有同步干净近端真值，近端电平高可能包含噪声，双讲未给听感判定。首轮汇总时 NumPy 布尔值无法序列化，显式转换为 Python 布尔值后重跑全部 16 组，只有第二轮生成完整报告。

## 开发结果和失败保留

- [484](FE_F10_484_PLAN.zh-CN.md) · [数据](FE_F10_484.results.json)。每轮 126 次处理。A 为 NR 加 AGC，B 关闭 AGC，C 使用 NN 替代 NR。B、C 均未全面超过 A。两种自研默认后端把 NS 下限从 0.12 降至 0.08，平稳噪声只改善约 0.03 dB。
- [485](FE_F10_485_PLAN.zh-CN.md) · [数据](FE_F10_485.results.json)。模式 0 与两后端原版逐字节一致。模式 1 仅改初始参考延迟，纯回声校正衰减 17.95 至 25.20 dB，但有双讲退化。模式 2 加宽带差分增益后混噪近端相对投影约 −6 dB，否决。
- [486 和 487](FE_F10_486_PLAN.zh-CN.md) · [数据](FE_F10_487.results.json)。双麦平均、稀疏回声预测、宽带空间增益顺序对照。487 混噪 SI-SDR 仅约 0.12 dB。保留失败。
- [488](FE_F10_488_PLAN.zh-CN.md) · [数据](FE_F10_488.results.json)。分频后处理后混噪 SI-SDR 为 14.90 和 14.85 dB，A 为 12.64 和 12.62 dB。相对 A、默认 MDF 和 NLMS 的开发检查通过。相对 486 参考缺口分别下降 0.000230 和 0.000135 dB，按零退化规则失败。简单回声只有两条线性路径，纯近端为两路完全相同的合成波形，几乎无误差的数值来自该构造和对数保护下限，不具备真人解释力。
- [490](FE_F10_490_PLAN.zh-CN.md) · [数据](FE_F10_490.results.json)。增加稠密残差拟合并用过去独立一块验证，复杂声路纯远端改善 1.34 和 3.04 dB，3 dB 条件仅 1/2。原两组也未满足额外 1 dB 条件。单轮否决。未据 489 调参。

484、485、487、488 各两轮 JSON 摘要一致。GCC 9.4 Release MDF 和 NLMS 各 66/66，五项研究单测通过。早期 ctest 不支持 --test-dir，已改为各自构建目录内执行。历史离线核验原范围通过、扩展仍失败（联合 2/240）。这些回归不覆盖新原型的设备实时性。

## 复现

仓库 e2a8eb61588e022c4fc5d68594fa42f75563c655 加本轮研究文件，Python 3.8、NumPy 1.24.4。以下从仓库根运行。设 B 为本地空构建目录，D 为 docs/research/frontend-evolution-v1。每个后端分别设置 K 为 MDF 或 NLMS。

```sh
cmake -S . -B "$B/$K" -DCMAKE_BUILD_TYPE=Release -DAP_AEC_BACKEND="$K"
cmake --build "$B/$K" --parallel 4
cmake -E chdir "$B/$K" ctest --output-on-failure -j3
cc -O3 -std=c11 -Wall -Wextra -Werror -Iinclude -I"$B/$K/generated" tests/research/f10_reference/common_replay.c "$B/$K/libaudio_pipeline.a" -lm -o "$B/$K/probe"
python3 -B -m unittest tools.codex_assets.test_f10_sparse_replay
python3 -B -m tools.codex_assets.f10_common_replay "$B" "$B/485.json" --baseline "$D/FE_F10_484.results.json"
python3 -B -m tools.codex_assets.f10_sparse_replay "$D/FE_F10_484.results.json" "$B/488.json"
python3 -B -m tools.codex_assets.f10_dense_replay "$D/FE_F10_488.results.json" "$B/490.json"
```

公共接口适配器由本次编写。完整外部回放需要本地合法持有的配套头文件、静态库、仿真器、原始录音和历史清单，未打包这些输入。CC_ARM 为 Linaro 6.3.1 arm-linux-gnueabihf-gcc，SDK 为本地模块目录，LIB 为 F10 静态库，QEMU 为 qemu-arm-static。清单摘要见 489 合同。

```sh
"$CC_ARM" -O2 -static -I"$SDK/base/include" -I"$SDK/sevc/include" tests/research/f10_reference/external_sevc_replay.c "$LIB" -lm -o "$B/vendor"
python3 -B -m tools.codex_assets.f10_common_replay "$B" "$B/484.json" --qemu "$QEMU"
python3 -B -m tools.codex_assets.f10_recorded_compare "$MANIFEST" tests/audio "$B/vendor" "$QEMU" "$B/489.json"
```

库 SHA-256 为 2067154a93250c2e35bab37153a252d6e4b436e5f8a8c9045ef54caf3e8598f1，仿真器为 c1abf0483df2df2f2110d725fc305c7a6478604c5df77b482f602ba97565cc27，原适配器 ELF 为 8e41bb98960aa4185e6bb79bae96f2612fee890694510ea44f7cd07cc90b7bc0。重建路径可能改变 ELF 身份。命令退出零只表示成功生成记录，判定读取 failures 或 comparisons。

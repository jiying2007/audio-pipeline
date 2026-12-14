# 第二十五批双麦延迟方向保护

[时序诊断](FE_F10_25_PLAN.zh-CN.md) · [方向候选 D](FE_F10_25_DIRECTION.zh-CN.md) · [失衡负例](FE_F10_25_IMBALANCE.zh-CN.md) · [加权候选 W](FE_F10_25_WEIGHT.zh-CN.md) · [实验数据](FE_F10_25.results.json)

## 逐帧归因

第 24 批 H 的开发指标全量重现。4 个运动窗和 48 条注入各 101 帧，帧号从 0 开始。第 5 条运动原窗的半幅带限语音、延迟 2 样点，H 从第 0 帧开始保护，第 25 帧退出后没有重入。第 13 条同条件直到第 18 帧才开启保护。两条的最佳整数延迟各有 100 帧为正，精确延迟切换 29、23 次。纯运动四窗口零延迟各占 56 至 79 帧。诊断输出 frames 顺序为最佳延迟、归一化实相关峰值、活动位、保护位。相关值只在输出时保留六位小数。

## 保护与反例

在 H 原判据之外，D 使用历史延迟符号均值的绝对值，W 将该值乘以非负平均相关峰值的平方根。两者均沿用 1/√2 门槛和 101 帧因果历史，活动中断即清空。方向只反映到达次序，不能识别语音来源。

| 方案 | 运动衰减 | 原注入 | 带限注入 | 带限最差 Δ SI-SDR | 四分之一幅复制运动中频 ≥3 dB |
|---|---:|---:|---:|---:|---:|
| H | 8/8 | 24/24 | 22/24 | −3.495 dB | 4/8 |
| D | 8/8 | 24/24 | 24/24 | −0.020 dB | 0/8 |
| W | 8/8 | 24/24 | 24/24 | −0.024 dB | 4/8 |

第 13 条运动在第二麦为第一麦四分之一幅、±1 样点延迟时，D 将 H 的 3.192 至 4.343 dB 中频衰减降至约 0.004 dB。W 八个视图均恢复到 H 的测量值，第 5 条原有四个不足 3 dB 的视图仍失败。等幅复制时三个保护方案均误保护，八个中频衰减均低于 0.01 dB。复制信号仅用于检验算法，不能代替真实双麦运动录音。

## 外部复核与验证

固定第十九批 12 个 AMI 片段的 144 个注入组合，逐项核验输入与原始分数。D 和 W 均为 141/144。第 13 条 TS3003a.C 峰值 750 的三个失败延迟均未改善，最低 −0.45768 dB。对比原均值，按 1e-10 dB 区分变化，D 改善 65、下降 67，W 改善 58、下降 68。不能用开发集改善推断外部收益。禁止据此调整阈值。单独的延迟方向与归一化实相关不足以解除限制，保留主机候选，不接入默认处理链。

[逐帧数据](FE_F10_25.frames.json)包含 5252 条帧决策。时序、开发、负例与外部重跑一致。两臂验证前缀不变、复位、无效样本、历史长度、麦克风交换与单路缺失。研究单测 4 项通过，MDF 和 NLMS 常规各 65 项、单麦各 61 项通过。主机项目测试不覆盖 ARM 时延或物理声学。

```sh
rtk proxy python3 -B tests/research/f10_reference/guard_timing.py
rtk proxy python3 -B tests/research/f10_reference/guard_direction.py
rtk proxy python3 -B tests/research/f10_reference/guard_direction.py --weighted
rtk proxy python3 -B tests/research/f10_reference/guard_direction.py --imbalance
rtk proxy python3 -B tests/research/f10_reference/guard_direction.py --imbalance --weighted
rtk proxy python3 -B tests/research/f10_reference/guard_direction.py --ami /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/guard_direction.py --ami /tmp/ap14-ami --weighted
rtk proxy python3 -B tests/research/f10_reference/test_motion_guard.py
```

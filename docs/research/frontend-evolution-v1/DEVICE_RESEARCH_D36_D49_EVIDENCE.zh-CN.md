# D36–D49 双麦研究证据索引

本索引核对基线 `22c744d6f5e989351f2a16df1ca0127a02c02624` 的正式记录和后续交接信息，未重跑算法。阅读时先区分测量能否复算、候选是否达到开发门槛、正式执行是否有终态。表内的近端误差和无近端能量来自固定开发窗口，不能推算真实通话成功率。

| 阶段与原始记录 | 可核验结论 |
|---|---|
| [D36](DEVICE_HELD_LAG_D36_RESULT.zh-CN.md) 延迟保持 | 混合近端与纯回声均可能保留稳定延迟，单靠前帧延迟无法分开两者。 |
| [D37](DEVICE_CAUSAL_RESIDUAL_MODEL_D37_RESULT.zh-CN.md)、[D38](DEVICE_CAUSAL_RESIDUAL_MODEL_D38_REVIEW.zh-CN.md) 因果残差模型 | D37 独立数值审计失败。D38 对六类点积和能量项使用 `math.fsum` 后通过数值核对，未改变 D37 的判定。 |
| [D39](DEVICE_DOWNSTREAM_D39_RESULT.zh-CN.md)、[D40](DEVICE_FREQUENCY_ABLATION_D40_RESULT.zh-CN.md) 下游与频带消融 | D39 核对 AGC 与 VAD 递推。相对 D39，D40 每臂 24 个含近端窗口的误差中位变化约 −6.19 dB，但每臂 72 个无近端窗口全部退化，残余能量中位增加约 16.72 dB。 |
| [D41](DEVICE_SPECTRAL_PROTECTION_D41_RESULT.zh-CN.md)、[D42](DEVICE_NOISE_CONDITIONED_PROTECTION_D42_RESULT.zh-CN.md)、[D43](DEVICE_POWER_ATTRIBUTION_D43_RESULT.zh-CN.md) 频带保护 | D41 和 D42 均未通过开发验收。D43 只增加功率归因测量，未修改算法。 |
| [D44](DEVICE_INNOVATION_NOISE_GATE_D44_RESULT.zh-CN.md)、[D45](DEVICE_POST_NS_PROTECTION_D45_RESULT.zh-CN.md)、[D46](DEVICE_RELEASE_PATH_ATTRIBUTION_D46_REVIEW.zh-CN.md) 噪声门控与保护位置 | D44 与 D45 的候选均被否决。D46 完成释放时序与路径失配的归因复核，不能据此判定唯一根因。 |
| [D47](DEVICE_CURRENT_INNOVATION_D47_RESULT.zh-CN.md)、[D48](DEVICE_CURRENT_MEASUREMENT_D48_RESULT.zh-CN.md) 当前帧创新量 | D47 完成 16 例后，第 17 例被旧测量约束拒绝，不能作为完整算法判定。D48 保持算法不变，修复测量后两臂均未达到开发门槛。 |
| [D49 实现](DEVICE_MAGNITUDE_LOWER_BOUND_D49_IMPLEMENTATION.zh-CN.md)及[执行前审查](DEVICE_MAGNITUDE_LOWER_BOUND_D49_IMPLEMENTATION_REVIEW.zh-CN.md) | 已有实现和执行前审查记录。交接记录还记载正式矩阵已启动，当前缺少可核验的正式结果和终态。 |

## D48 的两次复核分别证明了什么

[独立数值审计](DEVICE_CURRENT_MEASUREMENT_D48_REVIEW.zh-CN.md)覆盖 184 路、505,944 帧对应的 960 组测量。两臂各有 20/24 个近端窗口改善，但无近端窗口最大增量约 +16.87 dB，纯回声整段最大增量分别约 +2.39 和 +2.80 dB，均超过原 +1 dB 限制。测量可复算，算法仍未通过。

[整批文件回读](DEVICE_CURRENT_MEASUREMENT_D48_CLOSEOUT.zh-CN.md)的首次尝试在 180 秒超时，退出码 124，缺少内部完成回执。第二版用两个线程、每批最多 64 个文件、每块 64 KiB 流式计算摘要，增加阶段进度及父子进程分别记录的回执。父进程约 42.94 秒结束，核对输入 11,744 项、工件 1,884 项、末尾文件 13,663 项。原 180 秒上限不变，未重算 DSP。首次尝试没有阶段进度，不能据第二次用时推断首次超时原因或量化加速比。

## D49 的证据缺口

交接记录引用的实现及审查文档 SHA-256 分别为 `306ab9cda1bf5c42affcc530eaab956187d1232c47753c9433a8ec66a0533247` 和 `28ca2f845547fb59d8990966f1a3e7a981b262b4053047443dfeacde52c47f0a`，与上述两个版本库文件一致。摘要只确认文档身份。核对时未取得该次正式执行的终态回执、结果绑定和独立全量复算记录，不能断定该进程仍在运行，也不能判为成功或失败。恢复时应先核对同一次执行的原始证据，避免重复启动。

这些记录没有建立与 AISpeech 的整链同条件对比，也没有提供新真机测量或替换授权。

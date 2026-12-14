# FE-F10-113 移除每流 640 字节的保护帧

[预注册](FE_F10_113_PLAN.zh-CN.md) · [栈归因计划](FE_F10_113_STACK.zh-CN.md) · [生成规则](../../../tests/research/f10_reference/direct_frame/CMakeLists.txt) · [完整命令和证据](FE_F10_113.results.json)

第 112 批的独立 protected 数组不跨帧使用。峰值保护直接写入调用者 out，先记录未限制输出，再原地约束。只在 trace 非空时将约束后的帧保存到 core.work，随后才允许替换 out。当前帧的 render 已复制到同步环，capture 已结束，后续还原参考从同步环取值。下一次 push 会重写 work。调用方必须在下次处理前读完该诊断帧，输入、输出、诊断与实例存储相互独立，错误时丢弃输出。仅适用于现有同步 16 kHz 单麦研究探针。

| Cortex-A7 字节 | MDF | NLMS |
|---|---:|---:|
| 第 112 批状态 | 78704 | 68752 |
| 当前状态 | 78064 | 68112 |
| 到 80000 的余量 | 1936 | 11888 |
| 探针对象 text | 8746 | 8754 |

两个后端的 stream_step 自身栈由 2144 降至 2136，rolling_step 保持 224。新增复位对照使测试入口 main 从 3312 增至 3944。补充交叉对象仅将第二路复位测试的 trace 改回 NULL，main 回到 3312，逐后端 stream_step 反汇编摘要不变。原测试入口栈增长保留。未测线程总栈、真机速度或功耗，状态不含 Runtime 和调用者缓冲区。

按第 112 批准备对照，替换临时路径，运行 JSON 中 builds、checks、paired、commands 与 stack_control。逐命令比较第 61 批 equal_to_batch61_fields 所列完整对象，按从零计数的 repeat_indices 重复。五类音频、诊断和标志与第 112 批逐字节一致。双流隔离、64 帧有无诊断复位对照、全 S16、边界和错误拒绝通过。消毒构建在保护处理前以 NaN 覆盖输出和工作区。24 开发和 16 压力两次 Release、一次消毒；176 公开视图两次 Release，均逐项匹配原结果，历史退化保留。四配置主机 66+66+61+61 通过。

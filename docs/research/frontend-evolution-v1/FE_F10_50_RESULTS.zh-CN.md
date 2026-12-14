# 第五十批 · 修复同步 ALSA 队列重置后的错帧

[冻结计划](FE_F10_50_PLAN.zh-CN.md)和[编译命令、指纹及失败原值](FE_F10_50.results.json)。在第 49 批之后修改了同步示例，旧版可从基线 Git 对象读取并按计划哈希核验。旧版和新版共用 tests/test_alsa_duplex.c，编译后执行各命令中 -o 指定的测试程序，勿启动真实设备示例。

旧版 MDF 与 NLMS 各失败 4/12。EPIPE 或挂起后重新 prepare 均会丢弃测试队列中的前缀。播放只排入后 96 样点，送给 AEC 的却是整帧 160 样点。采集两路各拼入重置前的 64 样点。四个场景均漏报中断。

按 [ALSA PCM 错误处理说明](https://www.alsa-project.org/alsa-doc/alsa-lib/pcm.html) 区分 resume 和 prepare。重置后从头重传，在推入参考前合并通知方向与 XRUN。成功 resume 或 EINTR 保留偏移，EIO 停止。两个后端各 12/12，探针与示例 ASan/UBSan 复核一致，链接库为 Release。标准回归各 66/66，单麦各 61/61，单麦不构建固定双麦示例测试。

从 Ubuntu 软件源下载并按 apt 元数据校验开发包，仅在 /tmp 解包。ALSA 1.2.2 下 MDF 和 NLMS 均链接同步与 runtime 示例。非系统包含路径产生上游 pcm.h 第 610 行零长数组警告，按系统头路径另做严格语法检查通过。未改警告策略。没有打开设备，队列重置前可能已发声的前缀仍不可观测，不能由此推断回声改善、设备时钟或真实丢帧数。

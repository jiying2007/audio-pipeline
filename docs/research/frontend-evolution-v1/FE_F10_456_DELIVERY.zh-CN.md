# F10 研究交付与验收记录 · 第 437 至 456 批

2026-12-14，工作区本地基线 `7992af30c8da8d1b2fe5a908d2c71b57daea9b6b` 及未提交研究改动。第十批三个开发方向分别通过，扩展验收未通过。没有端到端产品通过结论。使用本地研究实现，未切换 AISpeech、未修改 QIVW、未提交发布、未操作设备。

## 验收表

|范围|证据|判断|
|---|---|---|
|显式参考缺口|[450](FE_F10_450_RESULTS.zh-CN.md) 的 80 个视图，两通道五种长度，10/10 组满足最差 ≤ +0.3 dB、最佳 ≤ −1 dB|原开发通过|
|因果保护|[450](FE_F10_450_RESULTS.zh-CN.md) 原场景 20/20、干扰 4/4，另见 [455](FE_F10_455_RESULTS.zh-CN.md) 压力 16/16|开发和压力通过|
|双麦原窗|[451](FE_F10_451_RESULTS.zh-CN.md) 四个固定折分别运动 4/4、语音 4/4，失活旁路 6/6|通过，未覆盖停声及时性|
|ARM|[447](FE_F10_447_RESULTS.zh-CN.md) 判据 text 584 B，单步静态栈 8 B，状态不超过 48 B。[454](FE_F10_454_RESULTS.zh-CN.md) 52800 跳、6 路原窗数值一致|仿真通过，特征由主机提供|
|独立语音|[452](FE_F10_452_RESULTS.zh-CN.md) 在读取评价输入前冻结模型。[453](FE_F10_453_RESULTS.zh-CN.md) 60 段录音 240 份视图，五项 72 → 80，联合 2/240，弱声单项丢失 1|未通过|
|独立缺口与保护|[455](FE_F10_455_RESULTS.zh-CN.md) EV2 单次、重复各 3/5，2、3 帧失败。公开注入 176 份，一份双退化、四份混合|未通过完整扩展要求|
|回归|MDF、NLMS Release 各 66 项，单麦各 61 项，共 254/254|通过|

三条原开发路径为独立实现。新双麦判据在不同观测窗的结果单独计分。不得将 450 的 10/10 当作 407 的 EV2 通过，也不得用 451 的原窗结果替代 453 的独立测试。实机时延、功耗、热和长稳未运行。

## 在解包根目录核验

```sh
sha256sum --check --quiet SHA256SUMS
python3 -B tools/codex_assets/f10_delivery_check.py --dry-run
python3 -B tools/codex_assets/f10_delivery_check.py --scope original
python3 -B tools/codex_assets/f10_delivery_check.py
```

[离线工具](../../../tools/codex_assets/f10_delivery_check.py) 仅依赖 Python 标准库。前三条本次应返回 0。最后一条默认为扩展验收，实际返回 1，应当保留失败状态。返回 2 表示缺文件、身份或结构错误。核验器从已存结果复算，不能替代实际音频重放。[第 456 批](FE_F10_456_RESULTS.zh-CN.md) 记录反例与测试方法。

[第一阶段记录](FE_F10_447_DELIVERY.zh-CN.md) 包含单独编译判据和固定向量的命令。按每份 results.json 的 command、commands、builds、hashes 和 sha256 定位详细复现实验所需的输入及程序。第 450、455 批复用既有程序；第 441 批消毒程序受编译源路径影响。完整复验需原工作树、历史工具链及经授权的录音。包中不分发音频、可执行程序、设备日志或 Git 仓，不自动改变宿主配置。暂存路径用于复现实验身份。

## 关键决策及证据边界

[443](FE_F10_443_RESULTS.zh-CN.md) 与 [444](FE_F10_444_RESULTS.zh-CN.md) 的 82 份误放都存在直接动作。只缩短保持不能消除这些视图。[445](FE_F10_445_RESULTS.zh-CN.md) 的离散历史约束促成 [446](FE_F10_446_RESULTS.zh-CN.md) 连续判据，弱声及时动作仍零。[448](FE_F10_448_RESULTS.zh-CN.md) 虽增加 32 份声学通过，弱声越线而被否决。[449](FE_F10_449_RESULTS.zh-CN.md) 开发集无单项丢失，仍不能消除独立评价损失。独立评价不能用来选参。后续需新增未用于选择的语音与跨背景输入，单独复验已知丢帧及弱近端。设备实验另需授权和实际硬件。

第 437 至 442 批 Provider 返回 ARCHIVED、persisted=true、reviewing，条目 `provider-63064d10baf0a53ef15deaccf91b5af17083e115f17f1292f27e39256b99aea8`。本记录只引用该条目，不把活动采集或本地文件视作后续批次的正式回执。

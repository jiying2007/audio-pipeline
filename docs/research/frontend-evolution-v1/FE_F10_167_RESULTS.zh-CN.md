# FE-F10-167 双路瞬时功率增加失败，淘汰

[预注册](FE_F10_167_PLAN.zh-CN.md) · [逐例数据与命令](FE_F10_167.results.json) · [背景配对](FE_F10_166_RESULTS.zh-CN.md)

第 163 批中频总功率从主麦瞬时值改为双路瞬时均值，保护标志全部相同。第 5 条纯背景后窗在 150、157、166 三个起点分别由 2.42、2.12、2.79 dB 降到 2.13、1.91、2.66 dB。16 个对照组合另有一个间隔中频由通过转为失败。

|512 个开发视图|第 163 批通过|本批通过|新增失败|
|---|---:|---:|---:|
|语音|453|451|2|
|间隔中频|416|384|32|
|间隔高频|512|512|0|
|后窗中频|304|304|0|
|后窗高频|512|512|0|

五项均无新增通过，不触发扩大复测。保留第 163 批作为研究对照。第 166 批与本批按 JSON 顺序复现，先生成第 163 批基线，再按 builds 在新目录生成候选，执行 zero 和两次 command。所有输入摘要、前缀及基线得分一致，Release 与 ASan/UBSan 逐字节一致。MDF、NLMS 标准各 66 项、单麦各 61 项 CTest 通过。未测设备。

下一步先区分短时功率突变和长期噪声估计偏差。可参考 [Gerkmann 和 Hendriks 的噪声功率估计研究](https://www.inf.uni-hamburg.de/en/inst/ab/sp/publications/paper-in-journals-pdf/2012-gerkmann-hendriks-ieee-transactions-on-audio-speech-and-language-processing.pdf) 对语音存在概率及跟踪延迟的讨论。本批未实现该论文算法。

# FE-F10-285 新公开语音身份核验

[预注册](FE_F10_285_PLAN.zh-CN.md) · [数据](FE_F10_285.results.json) · [程序](../../../tools/codex_assets/f10_digits_evaluation.py)

使用 [Jakobovski 等 Free Spoken Digit Dataset](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/26eb9aaf76e81b692f806f9140c2d2777410d7a1)，原作许可 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。按作者测试集划分选全部六位说话人的每个数字第 0 条。按预注册顺序拼接、截取前两秒、二倍线性插值及峰值归一化。六段各两秒，不能代表连续会话或宽带真实双讲。

[提交与 Git 文件标识](FE_F10_285_INPUTS.json)来自固定提交树。数据 download、tree 与 command 记录来源和验证方法，替换临时目录后执行。检查压缩包 SHA256、提交注释、60 个文件的 Git blob、字节长度、PCM 格式、样本数、文件和派生片段 SHA256。两次提取一致，错误文件拒绝，仓外帮助和预检、主机四组 66、66、61、61 项通过。音频仅内存处理，仓内只存身份和计数。

284 历史回归失败，按约定未对 279 执行 96 个评分视图。保留输入作为后续独立评价，禁止以此选参数。

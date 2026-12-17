# 第三十二批 NS 后验分子与分母交换

[预注册](FE_F10_32_PLAN.zh-CN.md) · [原始分解](FE_F10_32.results.json) · [上轮归因](FE_F10_31_RESULTS.zh-CN.md)

四组弱近端合成视图都支持分母变化主导晚段投影改善。下表为停止 AEC 权重更新相对于正常更新的投影增量。按 NS 后验比值的运算位置分组，P 和 N 只影响 NS，剩余项含复谱和 RES。每列四舍五入。

| 后端 | 配置 | 输入功率 P | 噪声估计 N | 剩余项 | 合计 |
|---|---|---:|---:|---:|---:|
| MDF | call | -0.022534 | 0.121020 | 0.012237 | 0.110723 |
| MDF | assistant | -0.018348 | 0.051036 | 0.006707 | 0.039396 |
| NLMS | call | -0.043964 | 0.161897 | 0.018872 | 0.136806 |
| NLMS | assistant | -0.035877 | 0.148537 | 0.010162 | 0.122822 |

每条轨迹先观测每帧 257 个频点的原生功率、噪声和 RES 增益，再回放四种功率和噪声组合。正常复谱与停更复谱各算两条单变量路径的均值。对固定功率和噪声的两个端点求复谱切换效应的平均，形成剩余项。此分组与第三十一批的增益开关不同，跨批只比较合计。

交换所用噪声来自另一条轨迹，不能在线获取。噪声贡献为正不能推出全面放慢噪声更新安全。普通双讲也观察到 N 为正、P 为负。第三十批仍仅 4/20 达标，保留回声和起音失败。下一步在正常 AEC 输入上单独约束噪声估计上升并复核纯音和路径跳变。

## 验证和复现

20 组共 40 条原生轨迹、160 次交换回放。原生及同源回放逐字节重现，前 200 帧、逐频点原始估计、RES 和噪声状态不变。所有指标重建误差在预注册容差内。两后端各拒绝六种异常输入，包括截断、半对哨兵、非有限数、零功率和比值溢出。Release 两次与 ASan/UBSan 一次结果相同。标准与单麦双后端分别通过 65、65、61、61 项。

先按[第三十批](FE_F10_30_RESULTS.zh-CN.md)生成原生及停更轨迹程序。下列命令重复构建 NLMS，替换 MDF 和 mdf32 为 NLMS 和 nlms32。消毒器配置沿用第三十批选项，各目录编号前加 san。

```sh
rtk cmake -S tests/research/f10_reference/posterior -B /tmp/ap6-mdf32 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=MDF
rtk cmake --build /tmp/ap6-mdf32 --target f10_posterior --parallel 4
rtk proxy python3 -B tests/research/f10_reference/posterior_analysis.py /tmp/ap6-mdf30 /tmp/ap6-nlms30 /tmp/ap6-mdf32 /tmp/ap6-nlms32
```

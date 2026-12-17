# 第三十一批 NS 与 RES 增益归因

[冻结方案](FE_F10_31_PLAN.zh-CN.md) · [逐场景差值](FE_F10_31.results.json) · [第三十批原始轨迹生成方法](FE_F10_30_RESULTS.zh-CN.md)

在两后端和两个配置的弱近端合成测试中，冻结权重后的晚段投影增量均主要来自噪声抑制增益响应。下表各列为冻结减正常更新。单位臂、NS 边际和 RES 边际三列相加得到最终增量，交互已由两项边际均分，不再另加。

| 后端 | 配置 | 单位臂 | NS 边际 | RES 边际 | 交互 | 最终增量 |
|---|---|---:|---:|---:|---:|---:|
| MDF | call | -0.002662 | 0.088665 | 0.024721 | -0.025988 | 0.110723 |
| MDF | assistant | -0.010404 | 0.029432 | 0.020367 | -0.017483 | 0.039396 |
| NLMS | call | -0.005543 | 0.095653 | 0.046696 | -0.048715 | 0.136806 |
| NLMS | assistant | -0.013312 | 0.105426 | 0.030708 | -0.031844 | 0.122822 |

两种增益共同施加时收益小于两者各自改变的收益之和。起音仍有风险，CALL 起音相对误差在 MDF 和 NLMS 分别增加 0.001777 和 0.000202。原干预仍只有 4/20 达标。该分解基于各自 AEC 输入和估计状态，不能单独证明噪声跟踪器有偏，也不证明降低 NS 强度可安全保留真实语音。

40 条轨迹的 FULL 乘积逐字节复现，每条轨迹各臂噪声估计一致。单位增益按一帧延迟重建，最大绝对差 4.48e-8 以内。Release 两次与 ASan/UBSan 一次结果一致。标准和单麦两后端分别各通过 65 和 61 项。仅开发诊断，未接入产品。

## 复现

先按第三十批生成两后端正常和冻结程序。下列构建命令对应 MDF，将 mdf31 和 MDF 分别替换为 nlms31 和 NLMS 构建另一后端。消毒版沿用第三十批编译和链接选项，将目录编号 30、31 分别换为 san30、san31。

```sh
rtk cmake -S tests/research/f10_reference/gain -B /tmp/ap6-mdf31 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=MDF
rtk cmake --build /tmp/ap6-mdf31 --target gain_unit gain_ns gain_res gain_full --parallel 4
rtk proxy python3 -B tests/research/f10_reference/gain_analysis.py /tmp/ap6-mdf30 /tmp/ap6-nlms30 /tmp/ap6-mdf31 /tmp/ap6-nlms31
```

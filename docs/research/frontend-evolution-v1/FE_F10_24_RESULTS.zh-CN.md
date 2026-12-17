# 第二十四批双麦中频语音保护

[开发分解](FE_F10_24_PLAN.zh-CN.md) · [相关性审计](FE_F10_24_CORR.zh-CN.md) · [G](FE_F10_24_GUARD.zh-CN.md) · [H](FE_F10_24_HALF.zh-CN.md) · [逐例数据](FE_F10_24.results.json)

## 开发诊断

以第十九批均值估计为声学对照。原四窗口的八个衰减与 24 个本地注入指标逐项重现。对每个混合输入只改变中频或高频的增益应用范围，保持相同历史估计。两种单带输出相加再减输入，与原输出最大误差 1.37×10⁻¹² PCM 以内。SI-SDR 不按频带线性相加。记录投影幅度变化与正交残差幅度变化，两者的 dB 差为 Δ SI-SDR。

原始开发语音 24/24 达标，但通过离线带限并恢复峰值的压力版本 0/24。最差项是第 13 条第 5 秒、延迟 2 样点、原幅，投影 −6.001 dB、残差 −0.041 dB，Δ SI-SDR 为 −5.960 dB。仅中频处理 −5.939 dB，仅高频处理 −0.009 dB。带限改变了频谱和能量，只能证明算法在这些输入上压低目标分量，不代表自然语音分布。

## 因果参考实现

每个活动帧在 1 至 3.4 kHz 内计算 ±2 样点五个整数延迟的实互谱和，用两麦平均功率归一化并取最大。累计最近至多 101 个活动帧的平均值，达阈值时旁路中频增益，继续更新功率历史。失活清空相关性历史。该量是归一化实相关，不是幅值平方相干函数。开发纯运动各窗口第 90 百分位约 0.658 至 0.749，带限混合组中位数约 0.835 至 0.926。原始混合与运动分布相近。

两臂只改变分界值。G 采用 0.75，H 采用 1/√2。H 在查看 G 的 AMI 结果前已冻结。两者均为主机 Python 参考，未接入库或 ARM。

| 版本 | 运动衰减 ≥3 dB | 原本地注入 | 带限压力 | 压力最差 Δ dB | AMI 注入 |
|---|---:|---:|---:|---:|---:|
| 原均值 | 8/8 | 24/24 | 0/24 | −5.960 | 141/144 |
| G | 8/8 | 24/24 | 20/24 | −4.903 | 141/144 |
| H | 8/8 | 24/24 | 22/24 | −3.495 | 141/144 |

H 遗留的两条开发损伤均是半幅、延迟 2 样点、第 5 秒，录音 5 和 13 分别为 −3.495、−0.720 dB。相对原均值，AMI 注入 Δ SI-SDR 差异绝对值超过 1e-10 dB 的视图中，G 改善 44、恶化 22，H 改善 60、恶化 59。两臂都没有改变第 13 条 TS3003a.C 峰值 750 的三个失败延迟，最低 −0.45768 dB。144 项来自 12 个语音片段的相关组合，复用开发运动，按第十九批哈希和对照逐项核验。两臂均不晋级。继续在开发数据研究低相关帧和延迟稳定性，不按 AMI 选阈值。

## 复现

沿用第十九批开发及 AMI 本地数据角色。开发分解与两臂开发、外部结果各复跑一致。4 个定向测试通过，覆盖前缀、失活、满窗、无效输入和补偿延迟。主机 MDF 与 NLMS 标准各 65 项、单麦各 61 项通过，只覆盖既有工程回归。下列程序输出包含失败的研究结果，命令正常结束不代表声学通过。

```sh
rtk proxy python3 -B tests/research/f10_reference/motion_loss.py
rtk proxy python3 -B tests/research/f10_reference/motion_corr.py
rtk proxy python3 -B tests/research/f10_reference/motion_guard.py
rtk proxy python3 -B tests/research/f10_reference/motion_guard.py --half
rtk proxy python3 -B tests/research/f10_reference/guard_transfer.py /tmp/ap14-ami
rtk proxy python3 -B tests/research/f10_reference/guard_transfer.py /tmp/ap14-ami --half
rtk proxy python3 -B tests/research/f10_reference/test_motion_guard.py
```

# 第十六批局部证据与双麦分频估计

[诊断与补测合同](FE_F10_16_PLAN.zh-CN.md) · [中频观测](FE_F10_16_MOTION.zh-CN.md) · [整带增益](FE_F10_16_BAND.zh-CN.md) · [净信号功率](FE_F10_16_SUB.zh-CN.md) · [数据与源码 SHA-256](FE_F10_16.results.json)

原验收不变。所有实验均在研究目录执行，分别重复两次，结果一致。没有可替换默认配置的候选。

## 增益前 VAD 的漏检

两后端、两配置、16 个合成输入合计 51,200 帧，每帧核验两条判定链。插桩和未插桩逐字节一致，第十五批输入及输出 PCM 哈希、活动指标一致。以 NS 后、AGC 前为基准，影子臂仅将本地信号换成延迟一帧的 NS 前输入，保持上游概率。原标签不移位，故包含交界处延迟。下表为峰值 750 的基准漏检帧，跨后端与配置重复计算，不能当作独立语音样本。

| 噪声 | 漏检 | 局部概率 ≤0.15 | 上游概率 >0.55 | 影子臂检出原漏检 |
|---|---:|---:|---:|---:|
| 恒低 | 16 | 16 | 0 | 0 |
| 恒高 | 2842 | 2816 | 376 | 0 |
| 升高 | 2016 | 1992 | 204 | 44 |
| 降低 | 2704 | 2688 | 496 | 0 |

局部证据为零时，上游概率乘 0.4 在这些漏检帧中没有一次超过 0.35。逐帧重算融合概率与保持计数一致。恒高噪声、种子 151、MDF CALL 的漏检帧中，NS 后 RMS 中位值 0.01342，入帧噪声估计中位值 0.01370。改用 NS 前信号后两值同时升至 0.02014 和 0.01930。64 组误报均减少，但 24 组弱声召回下降，恒高噪声的 8 组弱声召回全部为零。仅移动观测位置无法恢复局部对比度。后续应隔离噪声底的更新与冻结行为。VAD 在双讲判定之后，本实验不能证明 DTD 恢复。

## 双麦运动估计

| 中频单变量变化 | 第 5 条中频 dB | 第 13 条中频 dB | 两条高频 dB |
|---|---:|---:|---|
| 第十一批差分 | 0.879 | 1.023 | 3.647 / 3.506 |
| 双麦功率均值 | 1.012 | 2.526 | 3.647 / 3.506 |
| 统一中频增益 | 1.574 | 3.387 | 3.647 / 3.506 |
| 分子扣除估计噪声 | 2.058 | 4.096 | 3.648 / 3.506 |

第 5 条仍低于 3 dB。最后一臂同相注入 Δ SI-SDR 为 +0.009 至 +0.028 dB。虽未全部满足，也额外执行预先规定的第二麦延迟 1 或 2 采样敏感性检查，8 例均高于 −0.3 dB。仅限开发注入。未来扰动、失效清空和尾部排空通过。因果性仅覆盖已提供活动标志下的频谱处理，轮速时钟原点仍靠离线记录估计，Python 参考实现未测 ARM 实时性。

## EV3 参考活跃窗

沿用[第十五批语料、许可与探针](FE_F10_15_RESULTS.zh-CN.md)，原 EV2 失败保留。静态双讲标签录音从 0 开始，10、20、30、100、1000 ms 缺口恢复偏离相对补零依次为 +0.017、+0.112、+0.323、+0.126、−0.032 dB。30 ms 超出 +0.3 dB。运动录音最早符合原采样率条件的窗口从 20 ms 开始，转换后的首个 10 ms 缺口功率为 3.08×10⁻⁶，低于 10⁻⁵，按约定不重选。五组均缺配对，不能得出完整双讲评价。语料标签不保证窗口内近端发声。

## 复现

沿用第十五批工作树、NLMS 缺口构建和锁定语料，第十一批开发录音按原清单检验。

```sh
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf16 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=MDF -DF10_PRE_GAIN=ON
rtk cmake --build /tmp/ap6-mdf16 --target f10_pre f10_vad_trace --parallel 4
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms16 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=NLMS -DF10_PRE_GAIN=ON
rtk cmake --build /tmp/ap6-nlms16 --target f10_pre f10_vad_trace --parallel 4
rtk proxy python3 -B tests/research/f10_reference/vad_trace.py /tmp/ap6-mdf16 /tmp/ap6-nlms16
rtk proxy python3 -B tests/research/f10_reference/active_gap.py /tmp/ap6-nlms15e /tmp/ap9-corpus
rtk proxy python3 -B tests/research/f10_reference/online.py --mid-average
rtk proxy python3 -B tests/research/f10_reference/online.py --mid-band
rtk proxy python3 -B tests/research/f10_reference/online.py --mid-subtract
rtk proxy python3 -B tests/research/f10_reference/test_diagnostics16.py
```

主机重建 MDF 与 NLMS 常规各 65/65，单麦各 61/61。新增 4 项测试检查选窗、频点边界、非法输入与状态错位。

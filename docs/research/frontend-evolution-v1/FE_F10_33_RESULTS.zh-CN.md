# 第三十三批移动峰附近的噪声上升保护

[冻结方案](FE_F10_33_PLAN.zh-CN.md) · [逐例结果](FE_F10_33.results.json) · [第十批验证合同](FE_F10_10_VALIDATION.zh-CN.md)

开发 20/20 达到原条件，两段 P.808 材料的 16 个相关视图均有很小的正向变化。双讲标志仍未触发，起音没有改善。本轮只保留研究候选。

## 正常 AEC 输入上的单变量实验

利用当前已有的 512 点频谱，每帧比较当前峰周围三个频点的功率重心与 200 ms 前的重心。满足预注册集中度和位移条件时，将峰附近最多五个频点的噪声估计上升幅度限制在每帧 0.5%。不等待未来帧。只往噪声跟踪器写回受限值，后验计算使用同一值。每个进程处理单条流，20 个历史浮点数及游标和中心位置为测试程序静态变量，不能直接用于多实例。

| 弱近端 | 配置 | 限制的频点帧数 | 晚段投影增量 | 晚段相对误差变化 |
|---|---|---:|---:|---:|
| MDF | call | 317 | 0.216711 | -0.207503 |
| MDF | assistant | 356 | 0.210309 | -0.174103 |
| NLMS | call | 361 | 0.229584 | -0.220606 |
| NLMS | assistant | 346 | 0.223633 | -0.201249 |

弱声四组起音相对误差变化均为零。纯回声、跳变和固定 320 Hz 纯音共 12 组均未限制估计。计数单位为一个频点在一帧内实际受到限制，不能解释为触发帧数。合成弱声为扫频，固定纯音没有覆盖移动窄带干扰，需使用异类负例检查过度保护。

## 公开输入复核

Microsoft P.808 的 math1 与 math2 按原锁核对 Git blob 和 SHA256，使用 CC BY 4.0，来源和归属见[数据锁](../../../validation/hosted_real.datasets.lock.json)。不分发音频。两档峰值各 8 个视图，投影与相对误差均以补偿一帧后的完整注入窗计算。

| 峰值 | 投影增量 | 相对误差变化 |
|---|---:|---:|
| 750 | +0.0000449 至 +0.0005781 | −0.0007918 至 −0.0000575 |
| 3000 | +0.0010266 至 +0.0014333 | −0.0011808 至 −0.0007608 |

相同配置、峰值与后端下，两段的限制次数相同。两段材料的视图不能当成 16 个独立说话人。双讲触发帧数均为零。公开输入的微小收益无法证明听感改善，且与开发晚段使用不同计分窗。未用评价结果重新选参。

## 复现

原始输入及输出逐字节复现第三十批正常臂。20 组均验证将第 250 帧起的输入及回声估计置零不影响此前输出及噪声轨迹。开发 Release 两轮和 ASan/UBSan 一轮结果相同，主机标准及单麦各后端通过 65 和 61 项。验证集单次回放。未测实际 ARM 耗时。

先按[第三十批](FE_F10_30_RESULTS.zh-CN.md)构建正常臂。将以下 MDF、mdf33 分别换成 NLMS、nlms33 重复构建。消毒器配置沿用第三十批，目录编号前加 san。验证目录应含原锁中的两个 WAV。

```sh
rtk cmake -S tests/research/f10_reference/peak -B /tmp/ap6-mdf33 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_NS_ESTIMATOR=EMA
rtk cmake --build /tmp/ap6-mdf33 --target f10_peak f10_replay f10_fixed --parallel 4
rtk proxy python3 -B tests/research/f10_reference/peak_analysis.py /tmp/ap6-mdf30 /tmp/ap6-nlms30 /tmp/ap6-mdf33 /tmp/ap6-nlms33
rtk proxy python3 -B tests/research/f10_reference/peak_analysis.py /tmp/ap6-mdf30 /tmp/ap6-nlms30 /tmp/ap6-mdf33 /tmp/ap6-nlms33 --validation /tmp/ap10-p808
```

# F10 第十批研究结果

2026-12-12。基线 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b 加本地工作树。[开发合同](FE_F10_10_PLAN.zh-CN.md) · [独立注入合同](FE_F10_10_VALIDATION.zh-CN.md) · [逐例数据和哈希](FE_F10_10.results.json)。四个候选均未满足全部门槛，保留现有运行库配置。

## 参考缺口

两个候选分别复核第八批全部 80 个输入哈希、分窗和总窗误差。每行对应八条开发录音分通道处理的 16 个相关视图。数值为相对补零臂的恢复前 500 ms 误差功率变化，误差以完整参考臂为目标。负值表示偏离减小，不能解释为 ERLE。两个通道分别判定，每组最差不超过 +0.3 dB 且至少一例不高于 −1 dB。

| 人工缺口 | PARTIAL 有效历史比例 dB | NORM 分母下限 dB | NORM 超容差 |
|---|---:|---:|---:|
| 10 ms | −0.548 至 −0.020 | −2.627 至 +1.805 | 2 |
| 20 ms | −1.151 至 −0.108 | −5.658 至 +0.169 | 0 |
| 30 ms | −1.690 至 −0.201 | −8.270 至 +0.624 | 2 |
| 100 ms | −17.576 至 −0.734 | −16.949 至 −0.251 | 0 |
| 1000 ms | −16.804 至 −1.946 | −16.259 至 −1.178 | 0 |

PARTIAL 的 80 个视图都比补零偏离小，但只有 14 个视图优于第八批暂停臂。单帧缺口的第 4 条通道 0 改为 −0.032 dB，第 12 条通道 0、1 改为 −0.024、−0.020 dB，改善幅度很小。两个单帧组都没达到 1 dB，合计 8/10 组达标。NORM 达标 6/10 组。私有探针每进程一条流，远端标志为零只代表已知缺口，不能套用到真实静音。

## 弱声与双麦

JOINT 在 20 个合成条件中后 200 帧都没有观测到双讲激活，四组弱声均未达到投影增量要求。src/activity/ap_activity.c 要求远端激活且平滑、瞬时能量比同时满足触发条件。强制标志为 0 和 1 的程序检查分别重现 normal 与 posterior，不能用程序检查替代双讲检测效果。后续应先核对真实录音的远端电平、能量比及标注覆盖。

SPACE 仅在训练窗口用两路差分估计增量噪声，输出仍为通道 0。第 5、13 条的 3.4 至 7.5 kHz 背景分别下降 3.346、3.157 dB，1 至 3.4 kHz 仅下降 0.857、0.837 dB。四组注入 Δ SI-SDR 为 +0.0059 至 +0.0068 dB。训练输入改为双列数组时，初次复现因非连续列的浮点求和差异中止，最大约 1.8e−15 dB。恢复通道连续布局后，原第六批基线及第九批保护和运动结果精确复现，未放宽容差。

## 验证专用公开输入

[Microsoft P.808](https://github.com/microsoft/P.808/tree/83b5ce8c3c8654a74fbae2d6171e11018636a5a8) 的 math1、math2 录音依 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。按[仓库锁](../../../validation/hosted_real.datasets.lock.json)核验 SHA-256 与 Git blob。下混、取前两秒、缩放、叠加合成回声，仅保存指标。两段前缀相关系数约 0.99999938，不能视为两份独立语音证据。验证输入未用于选择参数。

16 个条件的 EMA 均精确复现原流水线，双讲标志均未触发，JOINT 与 EMA 的投影和相对误差均相同。峰值 3000 时投影约 0.471 至 0.504，峰值 750 时约 0.294 至 0.319。真值仅指注入分量，不具备真实双讲或独立干净语音真值的含义。

## 复现

从仓库根目录执行，沿用第八批本地开发录音。公开输入按锁中两个 math 路径取得，分别命名为 /tmp/ap10-p808/p808-math1.wav 和 p808-math2.wav。开发与验证分开运行。

```bash
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf10 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_NS_ESTIMATOR=EMA
rtk cmake --build /tmp/ap6-mdf10 --target f10_fixed f10_replay
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms10 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=NLMS -DAP_NS_ESTIMATOR=EMA -DF10_GAP_TRACE=ON
rtk cmake --build /tmp/ap6-nlms10 --target f10_fixed f10_replay f10_gap f10_trace_state f10_cadence f10_history f10_weighted f10_limited
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mcra10 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_NS_ESTIMATOR=MCRA
rtk cmake --build /tmp/ap6-mcra10 --target f10_replay
rtk python3 -B tests/research/f10_reference/check_probes.py /tmp/ap6-nlms10 /tmp/ap6-mcra10 --tenth
rtk python3 -B tests/research/f10_reference/history.py /tmp/ap6-nlms10 --variant weighted
rtk python3 -B tests/research/f10_reference/history.py /tmp/ap6-nlms10 --variant limited
rtk python3 -B tests/research/f10_reference/protection.py /tmp/ap6-mdf10 /tmp/ap6-nlms10 /tmp/ap6-mcra10 --tenth
rtk python3 -B tests/research/f10_reference/injection.py /tmp/ap10-p808 /tmp/ap6-mdf10 /tmp/ap6-nlms10
```

宿主两后端 Release CTest 各 65/65，NLMS 普通及 ASan/UBSan 探针检查通过，MCRA 对照为普通构建。损坏的公开输入和交换的后端目录均被拒绝。Cortex-A7 交叉编译后用 QEMU 对第 4、12 条两通道、两个候选的单帧缺口复核，8 组输出最大绝对差均为 0，逐帧更新调用次数一致。未执行 SSC305 实机、现场通话、唤醒及整机资源测试。

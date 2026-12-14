# 第十三批跨帧同步与增益活动验证

2026-12-12，基线 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b 加本地工作树。[验证计划](FE_F10_13_PLAN.zh-CN.md) · [增益观测](FE_F10_13_LEVEL.zh-CN.md) · [ARM 附录](FE_F10_13_ARM.zh-CN.md) · [逐例数据和哈希](FE_F10_13.results.json)。

## 跨帧同步

私有候选以首个大偏差候选延迟为准，对三次观测的完整帧计算带符号的归一化相关均值，平方后使用原最小相关门槛。该程序只支持单进程单流，未移入运行库。先复核原版与第十二批失败候选 C。原版能跟踪有干扰的真实变化，C 在干扰条件仍停在 40 ms，新检查拒绝了该反例。

新候选在 MDF 和 NLMS 两种配置均通过漂移与时间观测测试。初始 40 ms，在 2 秒后注入 80 ms 路径，分别测试零干扰和 0.30 增益的独立宽带干扰。两个后端在第 600 帧均为 80 ms，跳变与 AEC 重置各一次。原有前端六臂逐窗复现。下表为每 100000 帧滑移次数和跳变次数，裁剪前端不运行 AEC。

| 输入 | 原版 | 跨帧候选 |
|---|---:|---:|
| 固定周期基准 | 895 / 30 | 895 / 30 |
| 远端相位按秒回绕 | 0 / 52 | 0 / 52 |
| 近端相位按秒回绕 | 881 / 36 | 881 / 36 |
| 宽带远端 | 497 / 5 | 499 / 1 |
| 初始延迟为零 | 895 / 31 | 895 / 31 |
| 关闭漂移补偿 | 0 / 30 | 0 / 30 |

两个远端周期条件仍有误跳变，宽带滑移增加两次，综合检查退出 1，拒绝候选。三帧间相关稳定不足以排除稳定的周期假峰。后续需要单独测量不同延迟下参考本身的相似度，同时保留真实变化和干扰反例。

## AGC、限幅与 VAD

音频来源为 [Microsoft P.808](https://github.com/microsoft/P.808/tree/83b5ce8c3c8654a74fbae2d6171e11018636a5a8)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。[清单](../../../validation/hosted_real.datasets.lock.json)中的两段 48 kHz 单声道 degraded speech 经 SHA-256、Git blob 和 WAV 格式核对。文件名中的 40S 未当作时长。两端补一秒静音，尾帧补零，零远端，内部 16 kHz，输出 48 kHz。两后端结果相同，仅列一次。每行比较同一输入，开关 AGC 时输入电平和 NS 噪声指标相同。原始音频不随报告分发。

| 配置及录音 | 片段帧数 | 开启后能量变化 | VAD 关闭 AGC 时活动帧 | 开启时活动帧 | 判定不同帧 |
|---|---:|---:|---:|---:|---:|
| CALL female | 750 | +6.75 dB | 144 | 194 | 62 |
| CALL male | 735 | +7.48 dB | 162 | 174 | 66 |
| ASSISTANT female | 750 | +7.90 dB | 144 | 195 | 59 |
| ASSISTANT male | 735 | +8.79 dB | 162 | 186 | 64 |

开启 AGC 时外部峰值均为 26029，内部限幅配置 −2 dBFS。开关两臂均无 S16 满幅样点，不能排除内部限幅。CALL male 开启 AGC 时末尾静音第 40 ms 仍有活动，其余条件末尾无活动，所有条件最后半秒均静默。纯零负例、损坏来源拒绝、空输入与不完整帧检查通过。片段无逐帧语音真值，活动变化不能视为准确率改善或退化，不用于选参。

## 构建与复现

交叉编译时旧 GCC 对 test_sparse_credit 的循环局部事件报 maybe-uninitialized。保留原断言，显式零初始化后以相同严格警告重编。Cortex-A7 NEON QEMU 与宿主上，两后端的候选时间观测和漂移测试均通过；ARM 两种干扰条件也均跟到 80 ms。四个正式 Release 套件分别为 61、61、65、65 项通过。未执行实际 SSC305 测量。

从仓库根目录执行。按清单从固定版本下载环境测试目录的 40S_female1.wav 和 40S_male1.wav，分别放入 /tmp/ap13-p808 下，以对应清单 ID 加 .wav 命名。route_gate.py 输出 JSON 后应拒绝本轮候选。level.py 单独运行。

```bash
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf13 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DF10_UNIQUE_TRACE=ON
rtk cmake --build /tmp/ap6-mdf13 --parallel 4 --target f10_sync_bench f10_change f10_confirm_change f10_coherent f10_coherent_change f10_coherent_time f10_coherent_drift f10_level
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms13 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=NLMS -DF10_UNIQUE_TRACE=ON
rtk cmake --build /tmp/ap6-nlms13 --parallel 4 --target f10_sync_bench f10_change f10_confirm_change f10_coherent f10_coherent_change f10_coherent_time f10_coherent_drift f10_level
rtk python3 -B tests/research/f10_reference/route_gate.py /tmp/ap6-mdf13 /tmp/ap6-nlms13
rtk python3 -B tests/research/f10_reference/level.py /tmp/ap13-p808 /tmp/ap6-mdf13 /tmp/ap6-nlms13
```

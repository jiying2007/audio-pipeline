# 第九批 F10 参考恢复、语音保护与运动噪声

2026-12-12，研究基线 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b 加既有本地修改。[预先约定及首次中止记录](FE_F10_09_PLAN.zh-CN.md) · [逐例结果与哈希](FE_F10_09.results.json)。三个实验都未满足全部条件，不启用候选。

## 等到参考历史完全有效会加重短缺口偏差

首轮断言错误地把模块的 48 ms 当成 48 个样点。16 kHz 下滤波器实际有 768 个抽头。更正观察断言后，暂停更新至历史完整的候选在恢复前四帧各更新 0 次，第五帧更新 17 次，此后与第八批相同。候选使用当前缺口标记及已收到的样点计数，不读取未来缺口长度。私有探针每次进程仅处理一个实例，不能作为多流实现。

全部 80 个相关视图复现了第八批的输入哈希、两个分窗和总窗的基线结果。按相对补零的 500 ms 误差功率比计算，正值表示更偏离完整参考输出。表中每行来自八条已见录音各自的两个麦克风通道，不能按独立样本计算置信度。

| 人工缺口 | 通道 0 最差 dB | 通道 1 最差 dB | 超过 +0.3 dB | 比第八批更差 |
|---|---:|---:|---:|---:|
| 10 ms | +5.927 | +6.176 | 13/16 | 16/16 |
| 20 ms | +2.549 | +2.317 | 6/16 | 10/16 |
| 30 ms | +2.210 | +2.149 | 6/16 | 8/16 |
| 100 ms | +0.127 | −0.129 | 0/16 | 11/16 |
| 1000 ms | −0.057 | +0.262 | 0/16 | 8/16 |

单帧缺口时，第 4 条通道 0、1 分别增加 4.411、2.949 dB，第 12 条增加 5.410、4.170 dB。只有 100、1000 ms 的四组满足组内条件。不能用这些开发结果主张真实通话回声变化。下一步优先区分缺口期间丢失的有效历史更新与恢复后的失配，禁止按最终缺口长度回选策略。

## 弱声和电机噪声

TRACK-09 在原语音概率保护上增加同频点功率上升条件。两后端、两配置的原五场景结果全部复现。四组弱声后段投影相对 EMA 增加 0.235 至 0.268，正常与弱声误差均满足要求。但 320 Hz 干扰后段功率增加 2.14 至 5.25 dB，路径跳变后增加 1.31 至 1.76 dB，MDF CALL 纯回声也未达标。继续以非语音反例约束后续方案。

POWER-09 保持轮速、分频、下限、输入和单位增益检查不变。功率谱减法在第 5 条的两个频带下降 0.612、1.814 dB，在第 13 条下降 1.337、2.132 dB。四个读数都低于原方法和 3 dB 目标。四例注入 Δ SI-SDR 为 +0.004 至 +0.009 dB。当前开发录音不能用于独立验收。

## 复现与边界

从仓库根目录执行，输入要求沿用[第六至八批](FE_F10_06_08_RESULTS.zh-CN.md)。保留原结果文件用于逐例比较。若只提供合成输入，无法完成运动与缺口对照。

```bash
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf09 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_NS_ESTIMATOR=EMA
rtk cmake --build /tmp/ap6-mdf09 --target f10_fixed f10_replay
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms09 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=NLMS -DAP_NS_ESTIMATOR=EMA -DF10_GAP_TRACE=ON
rtk cmake --build /tmp/ap6-nlms09 --target f10_fixed f10_replay f10_gap f10_trace_state f10_cadence f10_history
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mcra09 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_NS_ESTIMATOR=MCRA
rtk cmake --build /tmp/ap6-mcra09 --target f10_replay
rtk python3 -B tests/research/f10_reference/history.py /tmp/ap6-nlms09
rtk python3 -B tests/research/f10_reference/protection.py /tmp/ap6-mdf09 /tmp/ap6-nlms09 /tmp/ap6-mcra09
rtk python3 -B tests/research/f10_reference/check_probes.py /tmp/ap6-nlms09 /tmp/ap6-mcra09 --ninth
```

宿主 MDF 和 NLMS 各 65/65 通过。NLMS 的 ASan/UBSan 构建通过探针检查，MCRA 对照为普通构建。第 4、12 条两个通道的 10 ms 暂停臂用 Cortex-A7 交叉编译及 QEMU 运行，输出与宿主最大绝对差 0，逐帧更新次数一致。未实测 SSC305、现场通话、唤醒或整机资源。

## 公开录音回归

按 [Microsoft AEC Challenge 锁定版本](https://github.com/microsoft/AEC-Challenge/tree/6c633d0a9d2a143a0e364899b91b06f127315b18) 的 14 个 WAV 逐文件核验哈希，使用仓库 hosted AEC 构建器及原策略。只检查现有 ap_process_pcm 基线，未把私有实验探针加入验证。两后端在同一批七例五场景中各通过 7/7，输出与参考相关性下降量中位数 MDF 0.001335、NLMS 0.009417。近端 SI-SDR 可用例数均为 0，不能推断语音保真或用于挑选候选。源版本字段为本地基线，工作树已有修改，另附处理器哈希。

复现时将锁定版本中清单指定文件按原相对路径放在 /tmp/ap9-source，按第六至八批同样的宿主 Release 严格警告配置分别构建 MDF、NLMS 的 ap_process_pcm 至下列目录。使用空输出目录。

```bash
rtk python3 -B validation/tools/build_hosted_aec_corpus.py build --lock validation/hosted_aec.datasets.lock.json --source-root /tmp/ap9-source --output /tmp/ap9-corpus
rtk python3 -B validation/tools/run_validation.py --source-revision 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b --corpus /tmp/ap9-corpus/corpus.json --policy validation/policies/validation-hosted-aec-smoke.json --dataset-lock validation/hosted_aec.datasets.lock.json --source-manifest /tmp/ap9-corpus/source-manifest.json --processor /tmp/ap2-release-mdf/ap_process_pcm --output /tmp/ap9-mdf-report.json --evidence-manifest /tmp/ap9-mdf-evidence.json
rtk python3 -B validation/tools/run_validation.py --source-revision 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b --corpus /tmp/ap9-corpus/corpus.json --policy validation/policies/validation-hosted-aec-smoke.json --dataset-lock validation/hosted_aec.datasets.lock.json --source-manifest /tmp/ap9-corpus/source-manifest.json --processor /tmp/ap2-release-nlms/ap_process_pcm --output /tmp/ap9-nlms-report.json --evidence-manifest /tmp/ap9-nlms-evidence.json
```

# F10 音频前端跨环境交接

方案入口见 [F10 全链路迭代方案](../../../../docs/research/frontend-evolution-v1/F10_AUDIO_PIPELINE_ITERATION_PLAN.zh-CN.md)。本交接以 audio-pipeline `7992af30c8da8d1b2fe5a908d2c71b57daea9b6b` 和相应 Verify 运行 [46645169187](https://github.com/jiying2007/audio-pipeline/actions/runs/46645169187) 为历史研究基线。工作跟踪见 [frontend-evolution-v1 #657](https://github.com/jiying2007/audio-pipeline/issues/657)。

## 取数和核验

- 两批 2026-10-09 F10 原始录音随仓库保存在 [`tests/audio/vocaltest_rpm240`](../../../../tests/audio/vocaltest_rpm240) 和 [`tests/audio/vocaltest_rpm480`](../../../../tests/audio/vocaltest_rpm480)，已存在于提交 `55a19bfe44f6fad35cd79407652fca0c1504acd4`。16 组开发样本，16 kHz PCM16、35 mm 双麦，覆盖两档转速下的安静、近端、远端、双讲及相应运动场景。
- [逐例回放记录](recording-verification.json) 给出 16 组各 7 项原件 SHA-256、评分窗口、C/D/E 探针身份和逐例指标。换环境后从仓库根执行 `python3 validation/research/evidence/f10-handoff/verify_recordings.py`。外置原始数据树可通过 `--audio-root` 指定，目录内应直接包含两批 `vocaltest_*`。这些样本参与过开发筛选，独立验收须用新轮次和素材。
- 对齐回放输入时，读取原始双麦和 `ref_raw.wav` 通道 0，保留各自时间轴。历史 `ref_used.wav` 是延后 20 样点的处理视图。沿用 F 的支路时，应使用其基准参考与时间配置。评分以记录中的固定窗口和对应探针延迟为准。

## 已验证的进展与反例

| 项目 | 可接续证据 |
| --- | --- |
| C/D/E 相同输入的 Host 对照 | E 相比 D，四个背景窗改善 2.63–4.42 dB，四个近端窗下降 0.77–1.10 dB，八个含播放窗的参考相关残留变化在 ±0.40 dB 内。480 RPM 运动背景仍弱于既有 AISpeech VOICE 录音。该观察来自不同 profile、不同语音活动的相对电平，实际通话需同模式验证。 |
| F 的已有失败 | 关闭 AGC 后，按实际转速辅助的合并／分方向 NS 模板仅改善 480 RPM 背景相对近端 0.20／0.24 dB，均未过 0.50 dB。恢复首帧追加 `RENDER_GAP` 通知也被淘汰，第二个 500 ms 恢复窗恶化 3.65–15.70 dB。 |
| 参考缺失状态 | 128 样点输入标记重分帧至 160 点。测试标记由实验注入器生成。显式标记驱动与固定时段驱动的输出在 Host 32 例、Cortex-A7 仿真 16 例逐样本一致。有效数字静音、未知标记与无标记路径保留各自基线。未知时保留原处理。 [Host 记录](reference-gap-17-host.json) · [ARM 仿真记录](reference-gap-17-arm.json) |
| 弱参考与双讲 | 已知数字衰减可校正。E 版对照只校正双讲能量分母，保持输入 PCM 幅度。在 Host 八窗中，参考相关残留恢复到未衰减 E 基线的 −1.13 至 +0.04 dB。估计倍率错误会显著恶化残留。一次 F10 独立文件回放的 18 个输出与 ARM 仿真匹配，校正组总 CPU 中位数与原参考组接近。数字衰减由实验注入，硬件调档的实际生效行为仍待测。 |
| 现场状态 | 历史板端诊断版来自 GROS 发布提交 `fd3bbbf182b734d1fd8aee18894c06e8554cbfe4`，制品 SHA-256 和源码关系见[构建回执](diagnostic-build-receipt.json)。回执中的 `application_executed=false` 描述它生成时的交叉构建阶段。后续历史设备记录曾读回同一制品，并在应用暂停期间发生网络 ADB 断开。重启后应用恢复，旧临时回采无法取回。这段后续过程来自交接会话，原临时 JSON 当前无法重新核验。每次上板应重新核验设备、网络和实际运行制品。 |

独立 C 原型和自测见 [`prototypes`](prototypes)。它们覆盖包时序、参考有效性和同源双路倍率观察，可在新的 Host 环境用 C11 编译器直接运行。实例没有接入产品处理路径。以下命令从仓库根运行。

```sh
cd validation/research/evidence/f10-handoff/prototypes
cc -std=c11 -O2 -Wall -Wextra -Werror reference_packet_contract_test.c -o /tmp/f10-reference-packet-test
/tmp/f10-reference-packet-test
cc -std=c11 -O2 -Wall -Wextra -Werror reference_validity_test.c -o /tmp/f10-reference-validity-test
/tmp/f10-reference-validity-test
cc -std=c11 -O2 -Wall -Wextra -Werror test_aec_reference_match.c aec_reference_match.c -lm -o /tmp/f10-reference-match-test
/tmp/f10-reference-match-test
```

## 私有重放制品

[制品索引](local-artifacts.json) 记录原工作区相对路径及已从本地文件重算的 SHA-256。Git 远端包含可公开的证据摘要、原始 Git 数据路径和原型。带录音、应用或可执行文件的本地打包原件需要从原工作区通过获准的内部通道取得。当前没有可核验的跨环境下载链接，换环境前应确认所需包已按索引转移。

在兼容的 SSC305 目标或 ARM runner 上，私有 `F10-ARM-AEC-REFERENCE-METADATA-v1.tar.gz` 解包后，先执行 `sha256sum -c SHA256SUMS`，再运行 `sh run-arm-gap.sh`。`F10_REPLAY_CASE` 可指定 `inputs.txt` 中的一例，`F10_REPLAY_ROUNDS=3` 可交错跑三轮。脚本需要新的 `results` 目录。评分和输出哈希按包内记录核对。

## 现场继续顺序

1. 用独立于业务进程的 USB ADB 或串口核验型号、启动 ID、运行程序 SHA-256 和音频通道所有者。确认现场能恢复音频服务后，再安排受控采集窗口。
2. 固定设备位置与录音条件。分别采同一 PCM 的低、中、高音量档和切档瞬间，以及固定音量档的强弱 PCM。保留送往播放端的同源 PCM、`ECHO_A` 原样点、参考有效字节数，以及 AI、AO、参考包可读的 PTS、序号、epoch 和事件边界。标记真实静音、无包、重排、路由切换和计数不可信。驱动契约按实际观测确定。
3. 先做只观察的参考对齐和幅度比较。只有同源增益差及生效帧均可信时才对比数字补偿。双讲先保留弱近端，并复试调档、远端自然响度变化和回声路径变化。
4. 将真实近端、远端、弱双讲和运动噪声 A/B 分配到独立录音。CALL、VOICE 分别与实际 AISpeech 配置比较。记录真实通话听感和整机 CPU、10 ms 帧 P99、积压、丢帧、RSS 及温升。当前实机 ECHO_A 配对回采、真实双讲和整机资源均待完成。

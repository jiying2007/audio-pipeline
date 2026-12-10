# F10 audio-pipeline 全链路迭代方案

[跨环境交接、逐例证据和原始录音核验](../../../validation/research/evidence/f10-handoff/README.zh-CN.md)

日期 2026-12-03。技术研究与 F10 集成准备。源码基线为 audio-pipeline `7992af30c8da8d1b2fe5a908d2c71b57daea9b6b`，对应 Verify 运行 46645169187。目标是在 F10 的 SSC305 资源约束内分别验证 CALL 和 VOICE 可替换 AISpeech 语音处理，继续使用 QIVW。方案用于研发与实测，研究归档候选与软件/设备验收分别判定。

## 基线与决策

- F 是声学开发基线，F-NEON 是已验证波形一致性的 ARM 资源对照。板端文件回放证据不代替真实通话、唤醒和整机业务负载。同条件设备 A/B 以实际配置的 AISpeech 作为对照，记录正在运行的应用、库、模型、配置和提示资源哈希。
- 16 条 F10 已公开给开发的 240/480 RPM 录音及四条同源已知近端注入混合用于开发回归。中位噪声底曾使四条混合通过，但 240 RPM 背景仅下降 0.96 dB。提高背景估计后，背景下降超过 2 dB，最差混合 SI-SDR 损失回到约 0.47 dB。分频限幅、50 ms 释放及中频辅助未同时完成门槛。不再以输出 AGC 的大幅衰减承担电机噪声抑制。
- 现场通话回声单列。已知参考回放中的良好数据不能解释用户现场回声。使用真实扬声器参考及通话对端片段核对同步、线性回声、残余回声和双讲。

## 各环节的候选、对照和证据

| 环节 | 实施任务 | 通过证据 |
| --- | --- | --- |
| 采集、播放参考、SYNC | 核对通道、极性、增益、削波、时钟、帧计数、XRUN、参考的实际取点。回放固定延迟、漂移、路径跳变与参考缺失。参考 A123X 固定／自适应对齐及 AEC3。 | 同一片段可定位至可信参考，已知扰动能检测并恢复。 |
| HPF、双麦 BF | 用 35 mm 几何比较左麦、右麦、平均、现有 BF 和固定方向分数延时；先标定再比较，覆盖偏轴和坏麦。参考 SOF TDFB。 | 恢复或改善语音覆盖，保留坏麦降级；电机结构传声单列。 |
| AEC、双讲、RES | 逐级消融 F。隔离参考对齐、滤波适配、路径恢复与非线性残余；有因果证据后才改对应节点。对比 F、实际 AISpeech、WebRTC AEC3、SpeexDSP。 | 远端回声下降，同时双讲近端可懂、无明显抽吸或断字，路径恢复可量测。 |
| NS、电机噪声 | 先固定 AGC。在现有频域 NS 内验证环境噪声与运动噪声估计、转速与启停状态辅助更新、分频带语音存在概率。验证过期遥测、不达速、掉头、滑行和语音重叠。IMCRA 作为经典设计参考，WebRTC NS、RNNoise、DeepFilterNet 作固定离线对照。 | 同近端响度下背景改善，近端、弱声、双讲和语音起尾均受保护。 |
| AGC、Limiter | NS 定型后加入可信近端响度跟踪和 NS 后残余噪声增益上限。参考 AGC2。通过级联消融检查 AGC 是否重新抬高噪声。 | 响度阶跃、弱声起音、静音、远端单讲、增益平稳及削波通过。 |
| VAD、VOICE、QIVW | 区分 DSP 语音证据、业务 VAD 与唤醒。对比 AEC 后的 F VAD、Silero 和 TEN；先旁路测，再考虑控制路径。VOICE 保持 QIVW 连续供帧。 | 分别测误触发、弱声双讲漏检、起尾延迟，验收真实 QIVW 唤醒率、误唤醒、播放中唤醒和延迟。 |
| Runtime、GROS 集成、ARM | 核对帧适配、参考队列、回调续接、CALL↔VOICE 切换。由 API/HDI 所有者管理暂停与恢复，保持上层 reader、订阅及业务会话。 | 核验首帧、丢帧、积压、切换、异常重启、通话退出恢复和提示音资产；同一制品测 CPU、P99、RSS 和温升。 |

## 参考实现及授权库分析

1. 对当前 AISpeech SEVC、SSC305 原厂路径、A123X ASP 分别绑定二进制哈希、BuildID、ABI、依赖、导出、链接映射、调用参数和预设。区分静态可见、实际链接、已运行分支。
2. 使用公开头及授权 SDK/HW 做受控黑盒干预，包括左右复制/互换、参考延迟阶跃、响度阶跃、NR/AGC 开关、双讲及 reset；记录输出、延迟、工作区与实际资源。SEVC 右麦复制一致只用于原有四条录音和对应关闭配置的复现。A123X QEMU 认证失败属于未运行算法，安排在有授权 C5 真机复核。
3. 归纳可验证的机制并独立实现。库字节、模型和权重分别核对权利、依赖和目标成本；每个改动能单独回退。公开结果与本项目实测分别报告。

## 批次与退出条件

1. **基线和数据。** 重放锁定的实录、冻结工作负载、录音／参考格式和指标。补采 240/480 RPM 纯运动、正常/弱近端、耳感回声复现、远端单讲和双讲。保存原始双麦、实际播放参考、近端数字语音原件和对齐标记、转速与帧时间轴。另留新说话人或新轮次作独立确认，候选冻结前不消费。
2. **两条线的因果验证。** 背景线先固定 AGC 验证 NS，回声线查找最先出错的节点。每个候选均维持旧开发反例和已知源 SI-SDR 下降至多 0.30 dB 的约束；配置变动单独编号。任何回声或近端退化逐场保留。
3. **冻结 CALL、VOICE。** 真实通话分别听远端回声与近端话音。VOICE 走实际 QIVW 识别链。等近端响度主观对照分别报告语音、背景和总体，再报告自然响度以及增益变化。候选通过后消费独立录音。
4. **上板前和板端短 A/B。** 可复现交叉构建；Host/ARM 回放、旁路与状态回归；绑定制品、配置、模型和资源；备妥同版本恢复包。现场先做隔离回放及资源，再验证带视频、网络和运动负载的真实通话/唤醒。记录平均及峰值 CPU、P99 帧处理、队列、丢帧、最小可用内存、RSS、温度、端到端时延。绝对预算先按当前实机基线冻结。
5. **替换验收。** CALL 和 VOICE 各自通过同条件 AISpeech 对照；预先指定的回声和运动噪声痛点有稳定改进，双讲近端、起音、唤醒和整机资源守住验收。覆盖唤醒、入/退出通话、重连、再唤醒、提示音及守护进程重拉。通过后才考虑去除正式包的 AISpeech 处理依赖，保留可恢复制品。

## 首批检查点

首批交付一份可对齐的新 F10 采集、一份现场回声的逐级归因，以及一个固定 AGC 条件下的转速辅助 NS 对照。独立输入和现场操作仍待取得。现有板端 ADB 只读检查曾确认正式应用持有资源，没有新采集。可复用既有 `app_audio_test`，运动实采由现场负责人员确认场地、看护和音频资源交接。

## 原始技术参考

查阅日 2026-12-03。参考实现用于机制对照。

- 双麦空间标定和固定波束。[Sound Open Firmware TDFB](https://thesofproject.github.io/latest/developer_guides/firmware/tdfb.html)
- 回声消除实现和逐场评价。[WebRTC AEC3](https://webrtc.googlesource.com/src/+/refs/heads/main/modules/audio_processing/aec3/) [SpeexDSP](https://www.speex.org/docs/api/speex-api-reference/group__SpeexEchoState.html) [Microsoft AEC Challenge](https://github.com/microsoft/AEC-Challenge)
- 背景谱、神经离线参考与输出增益预算。[IMCRA](https://www.webee.technion.ac.il/Sites/People/IsraelCohen/Publications/SAP_noise_estimation.pdf) [RNNoise](https://github.com/xiph/rnnoise) [DeepFilterNet](https://arxiv.org/abs/2305.08227) [WebRTC AGC2](https://webrtc.googlesource.com/src/+/06af5b5c6430883356abe5971533f13192c048ab/modules/audio_processing/agc2/adaptive_digital_gain_controller.cc)
- VAD 与主观语音评价。[Silero](https://github.com/snakers4/silero-vad) [TEN](https://github.com/TEN-framework/ten-vad) [ITU-T P.835](https://www.itu.int/rec/T-REC-P.835)

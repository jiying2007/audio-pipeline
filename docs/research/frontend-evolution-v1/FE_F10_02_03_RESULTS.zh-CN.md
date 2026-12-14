# F10 第二、三批研究结果

2026-12-12。对应[隔离合同](FE_F10_ISOLATION_02.zh-CN.md)、[迁移合同](FE_F10_TRANSFER_03.zh-CN.md)和[逐例结果与源码哈希](FE_F10_02_03.results.json)。本地工作树基于 7992af3，非远端 CI。本轮没有改变 SDK 默认参数、适配行为或公共接口。

## 结论

**四项候选均未通过。** 暂停适配未通过真实开发录音回放，提高最低增益增加纯回声，双抽头检测仍会把窄带干扰当近端，固定转频谐波缺乏稳定优势。保留上轮参考过期的指标保护。以下数据均不得用于宣称产品替换资格。

### 相同频域处理下的近端投影

五臂中，1 是直接 AEC，flat 是两个频域增益均为 1，ns 和 freq 分别只开启一种衰减，3 为联合。除 1 外保持相同窗及 160 样点补偿。所有单位增益臂和直接 AEC 的最大偏差不超过 1 PCM 单位。double 为调频合成源，weak 为其四分之一幅度。

| 后端 | 配置 | 近端 | 单位增益 | 仅 NS | 仅频域 RES | 联合 |
|---|---|---|---:|---:|---:|---:|
| MDF | call | double | 0.9494 | 0.6452 | 0.8866 | 0.5960 |
| MDF | call | weak | 0.9498 | 0.6164 | 0.8412 | 0.5397 |
| MDF | assistant | double | 0.9525 | 0.6534 | 0.8960 | 0.6071 |
| MDF | assistant | weak | 0.9530 | 0.6492 | 0.8513 | 0.5742 |
| NLMS | call | double | 0.9549 | 0.6260 | 0.8541 | 0.5551 |
| NLMS | call | weak | 0.9551 | 0.6258 | 0.8017 | 0.5213 |
| NLMS | assistant | double | 0.9561 | 0.6358 | 0.8713 | 0.5709 |
| NLMS | assistant | weak | 0.9564 | 0.6354 | 0.8174 | 0.5355 |

八个组合里仅 NS 对投影的影响均大于仅频域 RES。投影系数不能直接换算为可懂度或真人语音损失。NS-03 单独将最低增益提高至 0.35，MDF、NLMS 的 CALL 弱声投影分别增加 0.0382、0.0345，但 ASSISTANT 分别只增加 0.0281、0.0297。四个纯回声功率退化 0.352 至 0.773 dB，均超过 0.3 dB。未据此调整阈值。

### 已知参考缺口

模块配置为 16 kHz、48 ms、步长 0.22、适配间隔 1，双讲标志固定为 0。候选通过缺口期间置远端活动输入为 0 抑制适配，此输入也可能影响后端步幅状态。每种后端 15 个合成条件均降低恢复误差。录音实验使用真实开发录音的麦克风通道 0 和参考通道 0，人工挖去参考 100 ms。下表给出恢复后 500 ms 相对完整输出的偏离功率变化，正值为变差。合成的真值误差与录音的一致性偏离口径不同，不能直接横比。

| F10 编号 | 3 | 4 | 7 | 8 | 11 | 12 | 15 | 16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MDF / dB | 0.959 | -0.890 | 4.642 | 2.364 | 1.735 | 1.836 | 5.366 | 3.511 |
| NLMS / dB | -6.774 | -17.442 | -0.763 | 1.383 | -3.902 | -2.245 | 2.040 | 1.963 |

MDF 七例、NLMS 三例超出容差。这里的人工补零与 REF-01 停止推送是不同输入。下一项需要验证录音中参考与麦克风的时延、路径变化和近端活动如何影响完整输出自身的适配，不据此自动切换到另一后端。

### 状态和轮速

- MON-02 消除了合成单样点跳变误报，普通与弱双讲均达到 100% 命中，纯回声误报为 0。320 Hz 独立窄带干扰误报 100%。两条观测完全相同、仅语义标签不同的对照触发率相同，表明这组观测不提供声源身份。
- RPM-02 以原始麦克风 0 为输入。两个 240 RPM 窗实测平均 239.55 和 240.20 RPM，整阶相对半阶功率分别 +1.459、+0.399 dB。两个 480 RPM 窗实测 479.85 和 486.30 RPM，分别 +1.779、−0.177 dB。四窗均低于 3 dB。运动近端 6 和 14 号的 30 个块各有 6 和 4 个静止块，另各有 2 个过渡块。不能将整段视作匀速。此结果只检验指定阶次假设，不排除齿轮、结构共振或非稳态噪声。
- PAIR-01 用当前 MDF 处理器回放 16 条双麦、两个默认配置，32 个评分窗均无 PCM16 满幅样点，报告算法延迟均为 10 ms。有效 ERLE 帧按原始处理帧计数，音频电平按输出延迟补偿。ASSISTANT 仅为库内配置，未验证 QIVW 或 AISpeech 同条件表现。

## 复现

使用 Linux、CMake、C11、Python 3 和 NumPy。从根目录执行，下列示例为 MDF。另以 NLMS 和独立构建目录重复 stage、gap、ns、verify。后端由构建配置决定。历史开发录音、清单及 F 探针不随仓库分发，实录命令要求本地存在与 rpm.py 中固定 SHA-256 匹配的两份清单和全部原件。

```bash
rtk cmake -S tests/research/f10_reference -B /tmp/ap2-mdf -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF
rtk cmake --build /tmp/ap2-mdf --target f10_reference f10_stages f10_gap ap_process_pcm --parallel 4
rtk python3 -B tests/research/f10_reference/isolate.py /tmp/ap2-mdf stage
rtk python3 -B tests/research/f10_reference/isolate.py /tmp/ap2-mdf gap
rtk python3 -B tests/research/f10_reference/isolate.py /tmp/ap2-mdf monitor
rtk python3 -B tests/research/f10_reference/transfer.py ns /tmp/ap2-mdf/f10_stages
rtk python3 -B tests/research/f10_reference/verify.py /tmp/ap2-mdf
rtk python3 -B tests/research/f10_reference/transfer.py gap /tmp/ap2-mdf/f10_gap
rtk python3 -B tests/research/f10_reference/transfer.py motion
rtk python3 -B tests/research/f10_reference/transfer.py paired /tmp/ap2-mdf/pipeline/ap_process_pcm
rtk python3 -B tests/research/f10_reference/verify.py /tmp/ap2-mdf --recorded
```

verify 检查截断、尾随输入、非有限值、失效反馈、整阶与半阶对照、单位增益重建及前缀一致性。首次测试把两个程序的尾随数据退出码均预期为 7，检查探针确认 gap 返回 6，已分别校验。程序正常退出代表完成测量，候选判定另见 meets_local_targets。JSON 中 gap 的误差顺序为缺口、恢复，real 为恢复偏离，ns 的 delta 依场景分别为目标相对误差变化、投影增量和回声功率变化 dB。各组最终重跑与首次记录的逐例值一致。

Host GCC 9.4.0 严格构建，两后端各 65 项 CTest 通过。MDF 另用 ASan 与 UBSan 执行 verify --recorded。交叉使用 Linaro GCC 6.3.1、Linux arm、-mcpu=cortex-a7、关闭 Linux Runtime 和根测试，按上轮 QEMU 与 libc 路径增加 --qemu 和 --sysroot。ARM MDF 的 15 个合成恢复值和 8 个实录偏离值与 Host 在 0.001 dB 显示精度一致，未作逐样点相等声明。未测 SSC305 资源、整机或长稳。

# 第十一批全链路检查与迭代

2026-12-12。基线 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b 加本地工作树。见[实验合同](FE_F10_11_PLAN.zh-CN.md)、[逐例数据与覆盖缺口](FE_F10_11.results.json)、[单麦修复合同](FE_F10_11_GEOMETRY.zh-CN.md)、[修复后文件身份](FE_F10_11_GEOMETRY.results.json)。前一份数据记录配置修正前的双麦研究构建，后一份单列配置修正。未改变生产算法。

## 可复现故障与修正

单麦、内部 8 kHz 的 MDF 和 NLMS 原先都因默认包含双麦 BF 导致模块断言失败。新目录按麦克风上限生成默认列表，显式或缓存 BF 和单麦冲突时在配置阶段拒绝。切换回双麦时，保留用户自定义模块列表，需要恢复默认列表可用 `-UAP_MODULES`。

修正后两后端的单麦全套回归各有 15 项失败。ALSA runtime 示例覆盖了内部处理率上限，16 kHz I/O 无法进入 8 kHz DSP。现取默认内部率和请求 I/O 率的较小值。飞行记录器测试按实际配置区分匹配、采样率错误和通道错误。第一次配置子集检查只选 HPF，触发流水线缺失必需的 RESAMPLER，合法子集补上 RESAMPLER 后复测。同步接口新增空包、错误时钟和短帧读取后的参考完整性断言，两后端该封装的行命中从 57/60 到 60/60。

| 修复后严格 Release | MDF | NLMS |
|---|---:|---:|
| 8 kHz 内部、单麦 | 61/61 | 61/61 |
| 默认双麦 | 65/65 | 65/65 |
| 配置与缓存检查 | 6/6 | 6/6 |

## 算法与信号链

- 双讲观测覆盖两后端、两个配置、五场景及强近端正对照共 9600 帧。逐帧触发与保持复算一致，输出与默认 unity 构建一致。后 200 帧弱声和普通双讲的平滑能量比最大为 0.078、0.244，低于 1.5，瞬时比最大 0.084、0.289 也低于 1.35。正对照各激活 200 帧。只能解释这些受控输入。
- 额外使用残差连续性和功率突升来保护 NS，全部四组弱声和四组纯音仍未达标。后续应在开发集区分可预测的窄带干扰、回声失配和非平稳近端，先测误报和漏报，不直接下调全局双讲阈值。
- NLMS 按有效历史比例的平方加权，80 个相关视图均比补零偏离小，20 个优于第八批暂停臂。十组通过九组。单帧缺口通道 0 最佳 −1.014 dB，通道 1 最佳 −0.945 dB，后者没达到 −1 dB。拒绝晋级，不继续按这个边界拟合指数。
- 在线双麦差分采用静止样本校准，过去及当前最多 101 帧的中位谱，不需要运动训练段。20 ms 窗、10 ms 步进，额外一个步进的输出等待。第 5、13 条高频下降 3.647、3.506 dB，中频下降 0.879、1.023 dB。四例同相注入 Δ SI-SDR 为 +0.006 至 +0.010 dB。前缀因果、失效清空、重叠尾部排空后旁路通过。仍受静止校准和同相假设限制，Python 参考实现不用于实时线程。

## 全模块证据

两后端独立 GCC Debug 覆盖构建各 65 项通过。以下为 src 下全部 30 个 C 文件，分母是当前构建的可执行行，复测同步后累计计数，分支及数值正确性需要单独验证。MDF 2686/2827，NLMS 2557/2703。未编译的 NEON 另用 ARM 交叉构建检查。

| 文件 | MDF | NLMS |
|---|---:|---:|
| `src/activity/ap_activity.c` | 41/41 | 41/41 |
| `src/aec/ap_aec_mdf.c` | 194/199 | 未编译 |
| `src/aec/ap_aec_nlms.c` | 未编译 | 71/75 |
| `src/ap_build_info.c` | 2/2 | 2/2 |
| `src/arch/arm_neon/ap_kernels_neon.c` | 未编译 | 未编译 |
| `src/arch/scalar/ap_kernels_scalar.c` | 14/21 | 7/21 |
| `src/core/ap_pipeline.c` | 381/391 | 381/391 |
| `src/core/ap_pipeline_query.c` | 85/85 | 85/85 |
| `src/dsp/ap_fft.c` | 34/59 | 34/59 |
| `src/enhance/ap_agc.c` | 29/29 | 29/29 |
| `src/enhance/ap_noise_tracker.c` | 19/19 | 19/19 |
| `src/enhance/ap_ns.c` | 111/111 | 111/111 |
| `src/enhance/ap_res.c` | 21/21 | 21/21 |
| `src/enhance/ap_vad.c` | 43/44 | 44/44 |
| `src/enhance/ap_window.c` | 4/4 | 4/4 |
| `src/frontend/ap_beamformer.c` | 253/261 | 253/261 |
| `src/frontend/ap_hpf.c` | 16/16 | 16/16 |
| `src/frontend/ap_resampler.c` | 64/71 | 64/71 |
| `src/modules/ap_activity_module.c` | 29/30 | 29/30 |
| `src/modules/ap_aec_module.c` | 40/40 | 40/40 |
| `src/modules/ap_agc_module.c` | 5/5 | 5/5 |
| `src/modules/ap_beamformer_module.c` | 27/27 | 27/27 |
| `src/modules/ap_hpf_module.c` | 5/5 | 5/5 |
| `src/modules/ap_ns_module.c` | 8/8 | 8/8 |
| `src/modules/ap_res_module.c` | 6/6 | 6/6 |
| `src/modules/ap_resampler_module.c` | 33/33 | 33/33 |
| `src/modules/ap_sync_module.c` | 60/60 | 60/60 |
| `src/modules/ap_vad_module.c` | 5/5 | 5/5 |
| `src/platform/linux/ap_runtime.c` | 940/1017 | 940/1017 |
| `src/sync/ap_sync.c` | 217/217 | 217/217 |

| 环节 | 本轮证据与后续检查 |
|---|---|
| 采集、播放、参考 | ALSA 模拟恢复、短读、文件关闭路径通过。实际采样时钟、扬声器参考取点与 XRUN 未测 |
| 重采样、HPF、BF | 单麦构建与双麦拓扑回归通过。补测短历史重采样、偏轴、坏麦及真实间距 |
| SYNC、AEC、DTD | 非法输入后参考保留。人工缺口与受控检测已分开验证。真实丢失与远端静音需独立时间标记 |
| 残余回声、NS、VAD、AGC | 宿主回归和弱声反例。仍需标注的起音、误触发、限幅及端到端增益证据 |
| FFT、窗、内核 | 常用 FFT 和 ARM NEON 对照测试通过，通用 FFT 回退与 RMS 仍有未命中行 |
| 运行时、生命周期、诊断 | 单麦记录器和异常恢复已修复。设备线程负载、重连、休眠唤醒、长稳和功耗未测 |
| 产品接入 | CALL、ASSISTANT 的离线结果不能等同 VOICE 唤醒准确率。QIVW、AISpeech 同条件对照及四麦原型独立跟踪，未切换正式链路 |

## 资源边界

宿主默认双麦 Release 的 ap_bench 1000 各处理 100000 帧。MDF 与 NLMS 的 P99 为 99、549 µs，最大 203、920 µs，超时均为零。两个运行都报告 895 次滑移、30 次延迟跳变和 30 次 AEC 重置，需要结合基准刺激单独解释。不能据此认定现场同步正常。运行时状态各 32760 字节。ARM Cortex-A7 NEON 交叉构建在 QEMU 中执行 ap_state_size 得 78224、68272 字节，ap_module_tests、ap_tests 和 ap_fft_tests 两后端均通过。状态大小不含整个应用的堆栈、代码和队列外存储。未实测 SSC305。

## 复现入口

从仓库根目录运行。开发录音和旧版对照见[第十批](FE_F10_10_RESULTS.zh-CN.md)。覆盖率需要独立空构建目录，执行 CTest 后再运行 audit.py。

```bash
rtk python3 -B tests/research/f10_reference/geometry.py
rtk cmake -S . -B /tmp/ap11-mono-mdf -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_BUILD_MAX_INTERNAL_RATE_HZ=8000 -DAP_BUILD_MAX_MIC_CHANNELS=1
rtk cmake --build /tmp/ap11-mono-mdf --parallel 5
rtk cmake -E chdir /tmp/ap11-mono-mdf ctest --output-on-failure
rtk cmake -S . -B /tmp/ap11-cov-mdf -DCMAKE_BUILD_TYPE=Debug -DAP_AEC_BACKEND=MDF -DCMAKE_C_FLAGS=--coverage -DCMAKE_EXE_LINKER_FLAGS=--coverage
rtk cmake --build /tmp/ap11-cov-mdf --parallel 5
rtk cmake -E chdir /tmp/ap11-cov-mdf ctest --output-on-failure
rtk python3 -B tests/research/f10_reference/audit.py /tmp/ap11-cov-mdf
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdfdt11 -DCMAKE_BUILD_TYPE=Release -DAP_AEC_BACKEND=MDF -DF10_ACTIVITY_TRACE=ON
rtk cmake --build /tmp/ap6-mdfdt11 --target f10_activity f10_fixed
rtk python3 -B tests/research/f10_reference/activity.py /tmp/ap6-mdfdt11 /tmp/ap6-mdf10
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf11 -DCMAKE_BUILD_TYPE=Release -DAP_AEC_BACKEND=MDF -DF10_GAP_TRACE=ON
rtk cmake --build /tmp/ap6-mdf11 --target f10_fixed f10_replay f10_cadence
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlmsdt11 -DCMAKE_BUILD_TYPE=Release -DAP_AEC_BACKEND=NLMS -DF10_ACTIVITY_TRACE=ON
rtk cmake --build /tmp/ap6-nlmsdt11 --target f10_activity f10_fixed
rtk python3 -B tests/research/f10_reference/activity.py /tmp/ap6-nlmsdt11 /tmp/ap6-nlms10
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms11 -DCMAKE_BUILD_TYPE=Release -DAP_AEC_BACKEND=NLMS -DF10_GAP_TRACE=ON
rtk cmake --build /tmp/ap6-nlms11 --target f10_fixed f10_replay f10_cadence f10_paired
rtk python3 -B tests/research/f10_reference/history.py /tmp/ap6-nlms11 --variant paired
rtk python3 -B tests/research/f10_reference/protection.py /tmp/ap6-mdf11 /tmp/ap6-nlms11 /tmp/ap6-mcra10 --residual
rtk python3 -B tests/research/f10_reference/online.py
```

单麦和覆盖构建切换至 NLMS 时，分别替换后端名并使用独立目录。默认双麦去掉单麦和内部率两项限制。

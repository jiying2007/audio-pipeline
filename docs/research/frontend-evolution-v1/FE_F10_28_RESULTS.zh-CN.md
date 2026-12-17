# 第二十八批参考传递、事件丢失和迟到补交

[接口诊断](FE_F10_28_PLAN.zh-CN.md) · [通知限制](FE_F10_28_EVENTS.zh-CN.md) · [应用侧候选](FE_F10_28_BUFFER.zh-CN.md) · [逐帧结果与身份](FE_F10_28.results.json)

## 实际路径

在 Linux 主机上用链接器包裹 ap_aec_backend_process，逐帧核对进入后端的全部 160 个参考样点和控制标志，然后调用真实后端。每后端 8 种场景、2 种初始延迟、每种 12 帧，MDF 和 NLMS 共 384 次观察。每帧的合成标签为序号乘 1024 的 PCM16 常值。以下为第 5 至 9 次捕获收到的源序号，0 表示全零。

| 场景 | 0 ms | 20 ms |
|---|---|---|
| normal | 5 6 7 8 9 | 3 4 5 6 7 |
| silence | 5 0 7 8 9 | 3 4 5 0 7 |
| absent | 5 0 7 8 9 | 3 4 5 0 7 |
| reset | 5 0 7 8 9 | 3 0 0 0 7 |
| late | 5 0 6 8 9 | 3 4 5 0 6 |
| timed | 4 5 6 7 8 | 4 5 6 7 8 |
| skip | 5 5 7 8 9 | 3 3 4 5 7 |
| catchup | 5 5 7 8 9 | 3 3 5 6 7 |

- src/platform/linux/ap_runtime.c 的 ap_runtime_submit_frame 将 NULL 参考填零。工作线程对 NULL 报 AP_EVENT_RENDER_MISSING，仍推送一帧。silence 和 absent 的参考、写入量、远端与双讲标志完全相同，二者均不增加 render_gap_frames。不能从 AEC 看到的全零或远端活动推断真实缺包。
- reset 同时给 NULL 和明确中断，报告丢失 3 帧。累计丢失增加 3，AEC 重置一次，参考环重新从 160 样点开始。src/core/ap_pipeline_query.c 中的通知函数清空时序状态，不会插入三个历史槽。
- late 在第 7 次提交旧参考 6 并回退 stream_sequence。它占用当前推送位置，未补写旧槽。timed 给出同一时钟域的固定 10 ms 时间差，12 次观测均生效。src/sync/ap_sync.c 按 render_total、帧长和延迟读取，不按序号索引。时间戳用于估计延迟，没有独立旧帧补交接口。
- 直接调用时 skip 跳过第 6 次推送，曾经处理的标签再次进入 AEC。catchup 在第 7 次捕获前连续推送 6 和 7，环写入量追上，但已处理的第 6 次捕获不会重新计算。
- examples/alsa_runtime_duplex.c 的故障注入先清零播放缓冲再写播放设备，首帧报告中断。它与第 27 批保持物理回声、只丢参考的实验条件不同。

## 事件可见性

首次探针要求无丢事件，失败。改为每帧读取后仍有丢失。include/audio_pipeline/audio_runtime.h 在本地 HEAD 已将事件队列设为 2，相关定义可追溯到 967c278。docs/API_CONTRACT.md 明确事件尽力交付。每个后端实测 reset_0 丢 1 条，reset_20 丢 2 条。两种情况下缺失和中断通知均有收到，不能断定其他运行也会收到。zero_drops 保留 false，未把丢失事件当作音频帧丢失。音频提交、处理和 AEC 输入检查均覆盖 12 帧，未见输入队满或输出丢帧。

## 固定延迟补交

只在私有研究入口把 20 ms 固定对齐移到生产者的三个参考槽。时钟从同一流代次下的序号 1 开始。第 n 个捕获帧只提交 n−2 对应的已到达参考。前两帧提交显式静音，后续到期仍缺失时提交 NULL。参考到达时须有单独的播放帧号，过期、重复、超前和旧代拒绝。提交前必须完成本帧到达处理，指针在下一次写槽前交给 Runtime 复制。没有增加捕获等待帧。

在非零合成麦克风下，每个后端六组配对各 12 帧。第 6 个参考按时、晚 1 帧、晚 2 帧到达时，后端输入、控制标志和输出 PCM 均与完整 20 ms 对照逐样点一致。晚 3 帧和永久丢失匹配 NULL 对照，显式静音匹配零对照。启动 underruns 从 2 变为 0，因前两帧由生产者显式填零，指标语义改变。真实上游是否具备独立帧号和代次仍未证实。未接入默认库，不能用于证明动态延迟、漂移、真机性能、双讲保护或永久缺失恢复通过。

## 验证与复现

Release 和 ASan/UBSan 各自完整复跑结果一致。负例包括无效元数据、直接 NULL 推送和错误槽位。主机标准、单麦在 MDF 和 NLMS 分别 65、61 项通过。每次只挂起一个 Runtime 输入，未测线程压力。编译时仅私有构建关闭 unity 以观察后端入口。

```sh
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf28 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_NS_ESTIMATOR=EMA -DAP_ENABLE_LINUX_RUNTIME=ON -DF10_RENDER_PATH=ON
rtk cmake --build /tmp/ap6-mdf28 --target f10_render_path --parallel 4
```

将目录和后端分别换为 nlms28 与 NLMS 再构建。消毒版本目录后缀为 san28，追加 `'-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie' '-DCMAKE_EXE_LINKER_FLAGS=-no-pie'`。

```sh
rtk proxy python3 -B tests/research/f10_reference/render_path.py /tmp/ap6-mdf28 /tmp/ap6-nlms28
rtk proxy python3 -B tests/research/f10_reference/render_path.py /tmp/ap6-mdfsan28 /tmp/ap6-nlmssan28
```

# 第十二批同步滑移与路由跳变归因

本地 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b 加第十一批工作树。见[原始观测合同](FE_F10_12_PLAN.zh-CN.md)、[唯一性实验](FE_F10_12_UNIQUE.zh-CN.md)、[整帧复核实验](FE_F10_12_CONFIRM.zh-CN.md)和[十窗数据、失败与文件哈希](FE_F10_12.results.json)。仅为宿主研究，未修改生产同步和 AEC。

## 基准为何出现重置

基准按同一计数器生成渲染和采集，远端为 733 Hz，近端为 211 Hz，回声实际延迟为零，初始估计为 40 ms。没有注入物理时钟漂移或路由变化。完整 MDF 回放共 100000 帧，累计出现 895 次滑移和 30 次跳变。每帧的累计跳变与 AEC 重置完全相等。ap_pipeline_update_sync_metrics 收到 route_jump 后递增跳变计数并在 AEC 启用时重置。仅保留 HPF、BF、SYNC 后，十个 100 秒窗口的滑移、跳变和末帧延迟全部复现。裁剪臂没有 AEC，重置数为零。

表中每格为滑移次数 / 跳变次数。U 与 C 各自从同一原始源码单独生成。两次重复的基线数据完全一致，关闭 unity 后的原版六臂逐窗复现。

| 唯一变化 | 原版 | U 峰唯一性 | C 整帧复核 |
|---|---:|---:|---:|
| 无 | 895 / 30 | 1192 / 8 | 1404 / 0 |
| 远端按秒回绕相位 | 0 / 52 | 0 / 0 | 0 / 0 |
| 近端按秒回绕相位 | 881 / 36 | 1275 / 8 | 662 / 0 |
| 远端换等理论功率宽带 | 497 / 5 | 499 / 3 | 2283 / 0 |
| 初始延迟设为零 | 895 / 31 | 584 / 8 | 20 / 0 |
| 关闭漂移补偿 | 0 / 30 | 0 / 8 | 0 / 0 |

原远端理论上每秒重复。相邻秒同位置 PCM 的差值 RMS 在首窗为 55.08，末窗为 1070.50，远端相位按秒回绕时各窗均为零。大相位单精度计算会改变相关搜索输入，足以显著影响滑移。精确周期仍发生跳变，宽带也非零，不能把全部事件归结为相位误差。关闭漂移补偿消除了滑移，跳变仍存在。当前只证明合成输入上存在误判，不据此推断 F10 实机漂移。

## 两个候选均被拒绝

- U 将原小偏差的峰唯一性判定用于超过 20 ms 的跳变。两后端时间观测测试通过，但 test_drift_res.c 第 74 行均断言失败，漏检注入的真实延迟变化。
- C 仅在三次确认完成时以整帧重新计算相关平方，要求至少 0.5。两后端原漂移和时间观测测试均通过，宽带滑移却增至 2283。另用独立宽带远端，回声增益 0.25，第 200 帧之后将实际延迟从 40 ms 改至 80 ms。没有近端时两版都跟到 80 ms。叠加增益 0.30 的独立干扰后，两后端原版都跟到 80 ms、跳变一次，C 到第 600 帧仍为 40 ms、跳变零次。原始输出程序只报告读数，verify_change.py 对该漏检返回 1。
- 后续优先研究跨帧一致性和参考可辨识度。保留弱回声加独立干扰的反例，同时要求正确跟踪真实跳变、限制滑移与避免虚假重置。

## 构建与回归

原 ap_bench 在内部 8 kHz 单麦构建显式请求外部 16 kHz 单麦时两后端均返回 2。沿用默认配置内部率上限后，两者均可处理 100 帧。省略外部几何时使用当前 CALL 默认值。SYNC 启用时检查 render 提交返回值，未启用时跳过无效提交。无 SYNC 的裁剪构建另测四个命令均成功。单麦显式请求双麦仍拒绝。四个 Release 套件共 252 项通过，另跑配置检查 12 项和基准几何检查 16 项。未将相位回绕替换为默认刺激，未改变性能阈值。

## 复现

仓库根目录运行。实验使用独立静态库及私有编译单元。以下负例会产生非零退出码，应逐项记录。原第十一批 ap_bench 身份在合同中，当前修正版哈希在结果中。

```bash
rtk python3 -B tests/research/f10_reference/geometry.py --bench
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf12 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF
rtk cmake --build /tmp/ap6-mdf12 --target f10_sync_bench
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdfu12 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DF10_UNIQUE_TRACE=ON
rtk cmake --build /tmp/ap6-mdfu12 --target f10_sync_bench f10_unique f10_unique_drift f10_unique_time f10_confirm f10_confirm_drift f10_confirm_time f10_change f10_confirm_change
rtk proxy /tmp/ap6-mdfu12/f10_unique_time
rtk proxy /tmp/ap6-mdfu12/f10_unique_drift
rtk proxy /tmp/ap6-mdfu12/f10_confirm_time
rtk proxy /tmp/ap6-mdfu12/f10_confirm_drift
rtk python3 -B tests/research/f10_reference/verify_change.py /tmp/ap6-mdfu12/f10_change
rtk python3 -B tests/research/f10_reference/verify_change.py /tmp/ap6-mdfu12/f10_confirm_change
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlmsu12 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=NLMS -DF10_UNIQUE_TRACE=ON
rtk cmake --build /tmp/ap6-nlmsu12 --target f10_sync_bench f10_unique f10_unique_drift f10_unique_time f10_confirm f10_confirm_drift f10_confirm_time f10_change f10_confirm_change
rtk proxy /tmp/ap6-nlmsu12/f10_unique_time
rtk proxy /tmp/ap6-nlmsu12/f10_unique_drift
rtk proxy /tmp/ap6-nlmsu12/f10_confirm_time
rtk proxy /tmp/ap6-nlmsu12/f10_confirm_drift
rtk python3 -B tests/research/f10_reference/verify_change.py /tmp/ap6-nlmsu12/f10_change
rtk python3 -B tests/research/f10_reference/verify_change.py /tmp/ap6-nlmsu12/f10_confirm_change
rtk python3 -B tests/research/f10_reference/sync_bench.py /tmp/ap6-mdf12 --split /tmp/ap6-mdfu12 --variant unique
rtk python3 -B tests/research/f10_reference/sync_bench.py /tmp/ap6-mdf12 --split /tmp/ap6-mdfu12 --variant confirm
```

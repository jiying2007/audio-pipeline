# 第二十七批 NLMS 恢复状态分解与反向预测

[离线诊断合同](FE_F10_27_PLAN.zh-CN.md) · [独立预测合同](FE_F10_27_PREDICT.zh-CN.md) · [输入摘要和逐例结果](FE_F10_27.results.json)

## 状态替换

固定第十五批 E，恢复首帧进入前只替换一项状态。每个视图对完整与缺口轨迹分别从初始状态重放，到恢复起点后验证还原历史、权重两项即逐字节还原完整状态。重新运行四种分支，各测正常更新和步长为零两种条件。E 的私有静态缺失计数在恢复首样点清零，完整能量在每次有效更新前重写。两条对照在全部 80 个视图与独立进程 E 逐样点匹配，三窗缺口偏差逐项复现。验证时冻结模式使用同样冻结的完整状态为目标。只替换权重后冻结，残留历史差异在 768 样点后消失。该诊断使用不可在线获得的真值。

结果中 adaptive、frozen 各三列依次为原缺口、只还原历史、只还原权重相对同模式完整分支的均方偏差。bounded 是第 26 批 B 的对应测量。下表计数为只还原历史的偏差小于只还原权重的视图数，每格分母为 16。早窗为恢复 0–50 ms，晚窗为 50–500 ms。

| 缺口 ms | 正常早窗 | 正常晚窗 | 正常总窗 | 冻结早窗 |
|---|---:|---:|---:|---:|
| 10 | 12 | 10 | 12 | 6 |
| 20 | 10 | 16 | 11 | 6 |
| 30 | 14 | 16 | 14 | 3 |
| 100 | 14 | 14 | 14 | 6 |
| 1000 | 14 | 4 | 5 | 2 |

短缺口正常更新时早窗为 36/48，冻结时只有 15/48。录音 8 的 20 ms 缺口通道 0，正常更新早窗原偏差 7.339×10⁻⁵，单独还原历史为 4.704×10⁻⁵，还原权重为 6.135×10⁻⁵。冻结时还原历史反而使偏差从 1.990×10⁻⁴ 增至 4.122×10⁻⁴。历史与权重通过自适应更新相互影响，不能把两个干预的收益相加，也不能据此认为补齐历史必然改善真实语音。

## 帧级因果预测

首个恢复帧用已收到的 160 个参考样点做一阶反向预测。只填补过去缺失的环形历史，旧输出与权重不改。五档长度恢复前逐样点一致，修改被遮蔽的输入样本不会改变输出，修改下一帧及以后不改变首个恢复帧。该实验只适用于有明确标志的单流单次缺口。与纯离线替换程序分开编译。

| 通道 | 缺口 ms | 最佳 dB | 最差 dB | 总窗优于 E 的数量 |
|---|---:|---:|---:|---:|
| 0 | 10 | -1.594 | 0.558 | 4/8 |
| 0 | 20 | -1.946 | 1.214 | 2/8 |
| 0 | 30 | -3.971 | -0.330 | 5/8 |
| 0 | 100 | -17.132 | 0.806 | 5/8 |
| 0 | 1000 | -16.324 | -2.016 | 6/8 |
| 1 | 10 | -1.418 | 0.737 | 4/8 |
| 1 | 20 | -2.054 | 1.314 | 1/8 |
| 1 | 30 | -3.793 | -0.533 | 5/8 |
| 1 | 100 | -16.659 | 0.857 | 4/8 |
| 1 | 1000 | -15.390 | -2.341 | 6/8 |

每组最差须 ≤+0.3 dB 且至少一条 ≤−1 dB。对照为补零，目标为完整参考输出，负值更好。候选 4/10 组达标，11/80 条超过 +0.3 dB。录音 8 的 20 ms 两通道为 +1.084 和 +1.314 dB。保留负结论，未执行 EV2。一阶回推无法稳定替代真实缺失参考。后续应分开考虑上游丢失后有迟到参考可回填和完全无法取得原参考两类接口条件。不能将离线还原效果算成实时恢复效果。

## 验证与复现

诊断和预测各独立运行两次，JSON 相同。Release 与 ASan/UBSan 均检查静音、五种缺口、空输入、短读、非法长度及多余字节。主机 MDF 和 NLMS 标准各 65、单麦各 61 项通过。MDF 未参与 NLMS 状态替换，未做设备测量。

```sh
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms27 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=NLMS -DAP_NS_ESTIMATOR=EMA -DF10_GAP_TRACE=ON
rtk cmake --build /tmp/ap6-nlms27 --target f10_energy f10_cadence f10_predict f10_swap --parallel 4
rtk proxy python3 -B tests/research/f10_reference/gap_swap.py /tmp/ap6-nlms27 --test
rtk proxy python3 -B tests/research/f10_reference/gap_swap.py /tmp/ap6-nlms27
rtk proxy python3 -B tests/research/f10_reference/check_recovery.py /tmp/ap6-nlms27 --variant predict
rtk proxy python3 -B tests/research/f10_reference/history.py /tmp/ap6-nlms27 --variant predict
```

消毒构建使用 /tmp/ap6-nlmssan27，追加 `'-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie' '-DCMAKE_EXE_LINKER_FLAGS=-no-pie'`，重跑 --test 及 check_recovery.py。

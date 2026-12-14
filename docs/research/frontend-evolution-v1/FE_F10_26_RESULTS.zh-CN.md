# 第二十六批 NLMS 缺口后的归一化恢复

[原计划](FE_F10_26_PLAN.zh-CN.md) · [能量差](FE_F10_26_DEFICIT.zh-CN.md) · [当前能量上界](FE_F10_26_BOUND.zh-CN.md) · [逐例结果和探针身份](FE_F10_26.results.json)

## 实验设计

在私有 NLMS 探针中保留第十五批 ENERGY 的缺口期有效比例加权和能量补偿。每进程单流，仅一次已知缺口，用专门的人工标志注入。恢复后第 n 个样点，历史内剩余缺样数为 min(缺口样点数, max(768−n, 0))，按该数量占 768 的比例向当前归一化分母补偿。E 不再补偿，R 用缺口前最后一次完整更新的历史能量，D 用该能量高于当前能量的正差，B 在 D 上再限制正差不超过当前能量。补偿都在第 768 个恢复样点归零。未改正式库的静音语义或引入丢包检测。

重建 E 的可执行文件与第十五批同哈希，80 个开发视图结果逐字段一致。所有候选的完整参考、补零输出和更新轨迹与原对照一致。人工缺口臂与 E 的输出及五列统计直到恢复前完全相同，更新次数沿用第十五批约束。gap、early、late、total 分别覆盖缺口、恢复前 50 ms、其后 450 ms 与完整恢复 500 ms。每段数值为相对完整参考输出的偏差功率，delta_db 为候选与补零偏差之比，负值更好。JSON 中 pause 表示传入偏差函数的实验臂，vs_previous_db 对比原暂停更新。不能将偏差改善当作 ERLE 或听感改善。

## 开发结果

E 为 10/10，R 为 4/10，D 为 6/10，B 为 8/10。表中前三个结果列是各臂相对补零最差总窗 dB，第四列为 B 最好总窗。最后一列按早、晚、总窗顺序列出 B 比 E 偏差小的视图数，每项分母为 8。

| 通道 | 缺口 ms | R 最差 | D 最差 | B 最差 | B 最好 | B 优于 E |
|---|---:|---:|---:|---:|---:|---|
| 0 | 10 | 0.372 | -0.201 | -0.202 | -1.125 | 0 / 7 / 3 |
| 0 | 20 | 1.344 | 0.842 | 0.567 | -2.670 | 0 / 8 / 4 |
| 0 | 30 | 1.544 | 1.242 | 0.235 | -3.133 | 0 / 8 / 4 |
| 0 | 100 | -0.918 | -0.939 | -2.244 | -18.363 | 8 / 8 / 8 |
| 0 | 1000 | -1.242 | -1.372 | -1.941 | -16.946 | 7 / 8 / 8 |
| 1 | 10 | 0.316 | -0.130 | -0.130 | -1.027 | 0 / 7 / 3 |
| 1 | 20 | 1.096 | 0.635 | 0.375 | -2.748 | 0 / 8 / 4 |
| 1 | 30 | 1.261 | 0.990 | 0.019 | -3.067 | 0 / 8 / 4 |
| 1 | 100 | -1.009 | -1.027 | -2.446 | -18.390 | 8 / 8 / 8 |
| 1 | 1000 | -1.103 | -1.285 | -1.717 | -16.197 | 6 / 7 / 7 |

短缺口 48 个视图中，B 早窗 0 个优于 E，晚窗 46 个优于 E。两个越界均为录音 8 的 20 ms 缺口，早窗分别 +0.618、+0.419 dB，晚窗 −1.219、−1.258 dB，总窗 +0.567、+0.375 dB。各窗由功率单独计算，不直接相加。长缺口 32 个视图中 B 总窗 31 个优于 E。保留原分组和 +0.3 dB、−1 dB 条件，三个候选都未进 EV2，外部结果仅沿用[第十五批](FE_F10_15_RESULTS.zh-CN.md)的 E 失败记录。本系列停止继续调整分母。下一步可独立诊断恢复早期输入历史和系数误差各自的贡献。

## 复现

每臂完整开发集两次结果一致。Release 和 ASan/UBSan 逐臂检查首个变化帧、全静音参考、空流、短读、尾随数据和两个非法长度。双后端主机常规各 65、单麦各 61 项通过。MDF 只做工程回归。未测真机。

```sh
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-nlms26 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=NLMS -DAP_NS_ESTIMATOR=EMA -DF10_GAP_TRACE=ON
rtk cmake --build /tmp/ap6-nlms26 --target f10_cadence f10_energy f10_recover f10_deficit f10_bounded --parallel 4
rtk proxy python3 -B tests/research/f10_reference/history.py /tmp/ap6-nlms26 --variant energy
rtk proxy python3 -B tests/research/f10_reference/history.py /tmp/ap6-nlms26 --variant recover
rtk proxy python3 -B tests/research/f10_reference/history.py /tmp/ap6-nlms26 --variant deficit
rtk proxy python3 -B tests/research/f10_reference/history.py /tmp/ap6-nlms26 --variant bounded
rtk proxy python3 -B tests/research/f10_reference/check_recovery.py /tmp/ap6-nlms26 --variant recover
rtk proxy python3 -B tests/research/f10_reference/check_recovery.py /tmp/ap6-nlms26 --variant deficit
rtk proxy python3 -B tests/research/f10_reference/check_recovery.py /tmp/ap6-nlms26 --variant bounded
```

消毒构建目录改为 /tmp/ap6-nlmssan26，配置追加 `'-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie' '-DCMAKE_EXE_LINKER_FLAGS=-no-pie'` 并重复三条 check_recovery.py。

# 第三十五批单频点资源验证

[冻结方案](FE_F10_35_PLAN.zh-CN.md) · [哈希、数值误差与 ARM 对象](FE_F10_35.results.json) · [第三十四批对照](FE_F10_34_RESULTS.zh-CN.md)

第二路相位条件仅读取第一路频峰对应的一个复数。保留相同窗函数和原始 320 个实数样点，用双精度复数递推计算该频点的 512 点 DFT，省去存储完整变换的临时数组。第一路仍用原 FFT。

| Cortex-A7 交叉构建 | 第二路 FFT | 第二路单频点 | 变化 |
|---|---:|---:|---:|
| replay_ns_process 静态栈 B | 4912 | 816 | −4096 |
| replay.c.o text B | 5597 | 5477 | −120 |
| replay.c.o bss B | 4328 | 4328 | 0 |

两后端相同。编译器引入 sincos 引用。表中对象含测试代码，未包含外部函数、两套 AEC 或完整调用链。该优化达到预注册静态资源目标。无 ARM 运行时、整链内存、功耗和实时性结论。

## 等价范围

两后端分别测试 104 个频点 × 4 种信号。静音、末端脉冲、确定性宽带和同频正弦的最大归一化复数误差分别为 0、1.402e−9、2.077e−8、1.182e−7 以内，均低于 1e−5。分母为加窗样点绝对值和与 1 的较大者。数值对照仅在主机进行。相角刚好落在判据边界时，仍可能因舍入差异改变决策。

56 个视图的输出与噪声估计逐字节相同，限幅次数相同。结果文件中 hashes 与第三十四批 development.rows 同序。各视图两路独立未来扰动均通过，两个后端均拒绝截断和非有限输入。两轮 Release 和一次 ASan/UBSan 一致，标准及单麦两后端分别通过 65、65、61、61 项。声学仍为 36/56，侧向弱声和零延迟干扰失败均保留。不能据此将相位候选接入产品。

## 复现

先构建第三十三、三十四批，按下列命令构建本批。将 MDF、mdf35 换成 NLMS、nlms35 重复。消毒器配置沿用第三十三批，所有目录编号前加 san。交叉构建沿用第三十四批 ARM 参数，编号前加 arm，只构建 f10_single 并用同一工具链 size、nm 和 GCC 的 replay.c.su 比较。

```sh
rtk cmake -S tests/research/f10_reference/single -B /tmp/ap6-mdf35 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_AEC_BACKEND=MDF -DAP_NS_ESTIMATOR=EMA
rtk cmake --build /tmp/ap6-mdf35 --target f10_single f10_bins --parallel 4
rtk proxy python3 -B tests/research/f10_reference/single_analysis.py /tmp/ap6-mdf33 /tmp/ap6-nlms33 /tmp/ap6-mdf34 /tmp/ap6-nlms34 /tmp/ap6-mdf35 /tmp/ap6-nlms35
```

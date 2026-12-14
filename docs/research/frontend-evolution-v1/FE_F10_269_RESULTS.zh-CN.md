# FE-F10-269 逐点量化区间退出

[预注册](FE_F10_269_PLAN.zh-CN.md) · [数据](FE_F10_269.results.json) · [程序](../../../tools/codex_assets/f10_quantized_exit.py)

[C 探针](../../../tests/research/f10_reference/interval_exit/CMakeLists.txt)沿用主延迟和待输出帧，检查每个非零参考样点给出的两倍增益上下界是否有公共交集。用 int64 交叉相乘，参考为零而麦克风非零直接否决，全零参考不退出。只改变 266 的退出判据。[边界测试](../../../tests/research/f10_reference/interval_exit/bounds.c)在两后端 UBSan 下覆盖全零、单点相交、空交集、负参考、极值及零参考异常。

264 和 265 稀疏组保留 47/48，两个弱尾音反例仅第 300 帧产生收益，停声配对增量均归零，稳定 MDF 单帧旧失败保留。连续载波 40/40，原 208 激活丢失 0，两个窗口的混合与配对误差对 260 差值全零。两套纯回声控制均通过。尚未证明多径、噪声或真实数据上的收益。

按 builds 构建，用[生成程序](../../../tests/research/f10_reference/interval_exit/evaluate.cmake)执行 generate，把 command 与 san 的 sparse.py 替换为同哈希 sparse2.py，carrier_command 分别带和不带 --san。首次误将两次普通回放作为负例启动，核对后计为普通回放，另用 266 确认误传被拒绝。载波首次普通及消毒汇总的 NumPy 布尔序列化失败，转换为标准布尔后重跑。两套评价均两轮普通和一轮消毒逐项一致。主机四组 66、66、61、61 项通过。

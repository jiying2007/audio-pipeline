# FE-F10-247 流式双麦功率核对

[预注册](FE_F10_247_PLAN.zh-CN.md) · [数据](FE_F10_247.results.json) · [程序](../../../tools/codex_assets/f10_balance_stream.py)

[C 观察程序](../../../tests/research/f10_reference/balance_stream.c) 使用第 177 批的 spatial.c、spatial.h 和 recombine.inc。先按 objects 哈希核对生成源，再按 builds 和 command 执行，需替换临时路径。首次编译发现引号包含会选择同名本地源，已改为尖括号并重编，只有 packed 和 packedsan 用于测量。

648 × 330 × 4 个功率点，两轮一致。相对第 246 批逐点最大绝对差 2.750e−7 dB，逐视图分段平均绝对误差的最大变化 7.237e−8 dB，16 组判定保持。消毒版输出字节相同，静音、异常长度、非有限输入、复位和前缀一致性检查通过。主机 66、66、61、61 通过。

独立 balance_step 复用混合频谱。Cortex-A7 两次编译的对象及栈报告一致，text 416 字节，每流持久状态 128 字节，自身静态栈 88 字节。未计入外部 fmin、fmax、sqrt、调用者及已有 FFT 开销。没有真机计时和实际音质结论。

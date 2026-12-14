# 第三十八批同步双分支功率限制

[主合同](FE_F10_38_PLAN.zh-CN.md) · [评价合同](FE_F10_38_VALIDATION.zh-CN.md) · [逐例数据](FE_F10_38.results.json)

单帧上限消除了同波形干扰的超限，但四组弱声均未达到 +0.03，假设未通过。沿用第三十三批移动峰和正常 EMA 两路同步输出，保护分支超过正常功率 ×10^0.03 时按功率比平方根缩小整帧。预留两倍 FLT_EPSILON 的增益余量，复核缩放结果。没有使用真实标签或未来样点。主机对齐回放需要同时计算两个 NS 分支，未测端侧成本或听感。

| 后端 | 配置 | 弱声晚段投影变化 | 弱声晚段相对误差变化 | 干扰晚段功率变化 dB |
|---|---|---:|---:|---:|
| MDF | CALL | +0.017039 | −0.021301 | +0.299998 |
| MDF | ASSISTANT | +0.018088 | −0.019868 | +0.299998 |
| NLMS | CALL | +0.016317 | −0.019252 | +0.299998 |
| NLMS | ASSISTANT | +0.015452 | −0.017037 | +0.299998 |

原五场景 16/20，追加干扰 4/4，总计 20/24。第三十三批在原五场景 20/20、干扰 0/4。总数相同，失败对象不同。当前候选只读第一路，不将第二路时差变化重复计入分母。所有 9600 帧功率均在上限内。干扰功率距离上限极小，不代表消除了干扰。每帧统一缩放不改变帧内波形方向，若要同时提高投影和约束能量，需要独立核验频带选择对目标方向的影响。

## 外部复测

[AMI](https://groups.inf.ed.ac.uk/ami/download/) 复用第十九批混合耳麦窗口。[Microsoft P.808](https://github.com/microsoft/P.808/blob/83b5ce8c3c8654a74fbae2d6171e11018636a5a8/README.md#audio-clips-license) 使用锁内 math1、math2。来源和归属见[第三十六批](FE_F10_36_RESULTS.zh-CN.md)。合成注入，独立于参数选择。以原始正常臂为基准。改善要求投影上升且相对误差下降。没有双项退化或混合结果。

| 语料 | 峰值 | 视图 | 改善 | 持平 | 平均投影增量 | 平均相对误差变化 |
|---|---:|---:|---:|---:|---:|---:|
| AMI | 750 | 48 | 40 | 8 | 0.0010715 | -0.0014099 |
| AMI | 3000 | 48 | 46 | 2 | 0.0030777 | -0.0027077 |
| P808 | 750 | 8 | 8 | 0 | 0.0002641 | -0.0003542 |
| P808 | 3000 | 8 | 8 | 0 | 0.0011269 | -0.0008614 |

复核父候选及正常臂，评价覆盖相同 12 个 AMI 片段及 2 个 P.808 片段，不能视为新增 112 个独立样本。未用评价选参。开发两轮 Release 与一轮 ASan/UBSan 结果相同，静音、非有限、截断、旁路一致性及未来扰动检查通过，标准和单麦双后端各 65、61 项通过。

## 复现

先按第三十三批准备构建和消毒器程序，复用已核源语料目录。

```sh
rtk proxy cc -std=c11 -O3 -Wall -Wextra -Werror tests/research/f10_reference/power_limit.c -lm -o /tmp/ap-limit38
rtk proxy cc -std=c11 -O3 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie -no-pie tests/research/f10_reference/power_limit.c -lm -o /tmp/ap-limit38san
rtk proxy python3 -B tests/research/f10_reference/power_analysis.py /tmp/ap-limit38 /tmp/ap6-mdf33 /tmp/ap6-nlms33
rtk proxy python3 -B tests/research/f10_reference/power_analysis.py /tmp/ap-limit38san /tmp/ap6-mdfsan33 /tmp/ap6-nlmssan33
rtk proxy python3 -B tests/research/f10_reference/power_transfer.py /tmp/ap-limit38 /tmp/ap14-ami /tmp/ap10-p808 /tmp/ap6-mdf33 /tmp/ap6-nlms33
```

# 第四十八批主峰相角因果平滑

[预注册](FE_F10_48_PLAN.zh-CN.md) · [逐例结果](FE_F10_48.results.json)

原五场景 18/20，附加同波形干扰 4/4。两组 NLMS 仍未达到弱声 +0.03。相对第 44 批，四组弱声的投影均下降且接缝比均上升。保留失败，不升级候选。

| 弱声配置 | 平滑帧 | 父臂晚段投影增量 | 本批晚段投影增量 | 父臂接缝比 | 本批接缝比 |
|---|---:|---:|---:|---:|---:|
| MDF call | 137 | 0.030715 | 0.030064 | 0.949126 | 0.993887 |
| MDF assistant | 140 | 0.034057 | 0.033385 | 0.921391 | 0.955030 |
| NLMS call | 129 | 0.028339 | 0.025183 | 0.906219 | 1.000892 |
| NLMS assistant | 129 | 0.028328 | 0.025995 | 0.854029 | 0.919407 |

平滑帧为整段 400 帧中满足连续 11 帧同一峰位且功率超限的窗口数，使用二次拟合末端相位，仅旋转最强频点。接缝比按第 44 批输出第 201 至 399 帧的边界与帧内均方差分计算。相角波动较大不能证明对单个频点作因果拟合就能恢复语音。

## 原始阵列第一路复测

沿用[第四十五批授权来源、原始录音及窗口](FE_F10_45_RESULTS.zh-CN.md)。AMI Consortium / University of Edinburgh，[AMI Meeting Corpus](https://groups.inf.ed.ac.uk/ami/download/)，CC BY 4.0。按原配对共同峰值缩放，处理使用第一路。两档各 32 个视图，全部 64 个视图均为零次平滑，候选与第 44 批的投影和误差变化逐项相同。相对普通 EMA 的 50 个双项改善、9 个不变、2 个双项退化和 3 个混合结果均来自父臂。没有独立的平滑收益。没有据此调整窗口或阈值。

## 验证

开发集 9600 帧逐帧核验功率上限和旁路一致性。原始指标、相位跨界、峰位切换、静音、非有限、截断和未来扰动均通过。Release 父臂重复两次及 ASan/UBSan 父臂一次结果一致。Python 平滑代码不属于 C 消毒器覆盖范围。主机标准及单麦两后端各通过 65、61 项。按第 44、45 批准备程序和数据。

```sh
rtk proxy python3 -B tests/research/f10_reference/phase_smooth.py /tmp/ap-limit44 /tmp/ap6-mdf33 /tmp/ap6-nlms33
rtk proxy python3 -B tests/research/f10_reference/phase_smooth.py /tmp/ap-limit44san /tmp/ap6-mdfsan33 /tmp/ap6-nlmssan33
rtk proxy python3 -B tests/research/f10_reference/phase_smooth.py /tmp/ap-limit44 /tmp/ap6-mdf33 /tmp/ap6-nlms33 --validation /tmp/ap14-ami /tmp/ap45-array
```

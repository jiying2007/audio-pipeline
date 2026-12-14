# 第三十批单独停用 AEC 权重更新

[冻结方案](FE_F10_30_PLAN.zh-CN.md) · [原始指标与身份](FE_F10_30.results.json)

在已知合成注入边界上停止后端系数更新，最终输出 4/20 项达到原条件，仅两后端 ASSISTANT 的双讲及弱声达标。该干预使用特权时段，不能部署。第六批只冻结下游噪声更新，本批只改变 AEC 更新调用。活动标志、调度条件和降噪算法保持一致，下游接收的信号可以变化。

## 弱近端

以原始近端为目标。下表为冻结减正常更新的变化，相对误差越小越好。AEC 输出与输入同帧，最终浮点输出按一帧延迟对齐。起音为第 200 到 209 帧，晚段为 300 到 398 帧，均从零计数。

| 后端 | 配置 | AEC 晚段投影 | AEC 晚段相对误差 | 最终起音相对误差 | 最终晚段投影 | 最终晚段相对误差 |
|---|---|---:|---:|---:|---:|---:|
| MDF | CALL | −0.00266 | +0.32830 | +0.001777 | +0.11072 | −0.11689 |
| MDF | ASSISTANT | −0.01040 | +0.37627 | −0.001071 | +0.03940 | −0.02581 |
| NLMS | CALL | −0.00554 | −0.05990 | +0.000202 | +0.13681 | −0.18139 |
| NLMS | ASSISTANT | −0.01331 | −0.02396 | −0.002036 | +0.12282 | −0.14413 |

四组 AEC 晚段投影略降，但经下游处理后最终投影提高。不能把最终增益解释为 AEC 本身保留了更多语音。CALL 两组的起音相对误差增加，仍判失败。纯回声与路径跳变的最终晚段输出功率增加 10.53 至 21.24 dB，明显超过 +0.3 dB。该数值是输出功率变化，不能当作实测 ERLE。下一步需在相同 AEC 轨迹上分别核对降噪与残余回声增益的响应。

## 验证

私有 CMake 目标钉住两后端源码哈希。每视图独立进程。正常臂与无观测程序输出逐字节相同，冻结前 200 帧一致，活动与传递参数全程一致，冻结后无权重变化。Release 两轮及 ASan/UBSan 一轮 JSON 相同。主机标准及单麦在两后端各 65 和 61 项通过。仅为合成开发实验。

```sh
rtk cmake -S tests/research/f10_reference -B /tmp/ap6-mdf30 -DCMAKE_BUILD_TYPE=Release -DAP_STRICT_WARNINGS=ON -DAP_NS_ESTIMATOR=EMA -DAP_AEC_BACKEND=MDF -DF10_ACTIVITY_TRACE=ON
rtk cmake --build /tmp/ap6-mdf30 --target f10_adapt f10_hold f10_fixed --parallel 4
```

将目录和后端改为 nlms30 和 NLMS 重复。消毒目录后缀为 san30，配置追加 `'-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie' '-DCMAKE_EXE_LINKER_FLAGS=-no-pie'`。

```sh
rtk proxy python3 -B tests/research/f10_reference/adapt_hold.py /tmp/ap6-mdf30 /tmp/ap6-nlms30
rtk proxy python3 -B tests/research/f10_reference/adapt_hold.py /tmp/ap6-mdfsan30 /tmp/ap6-nlmssan30
```

# F10 第 437–447 批研究交付

本地基线 `7992af30c8da8d1b2fe5a908d2c71b57daea9b6b`，含工作区研究改动。2026-12-14。本次交付用于复核，未提交或发布，未改动 AISpeech、QIVW 或设备。远端 main 的检查不覆盖该工作区。

## 结论

- [437](FE_F10_437_RESULTS.zh-CN.md) 定位零掩码。[438](FE_F10_438_RESULTS.zh-CN.md)、[439](FE_F10_439_RESULTS.zh-CN.md) 显示等权混合对第二麦延迟敏感。
- [440](FE_F10_440_RESULTS.zh-CN.md)、[441](FE_F10_441_RESULTS.zh-CN.md) 保留第一麦相位，开发集两组声学各新增两份。[442](FE_F10_442_RESULTS.zh-CN.md) 预留评价未新增通过，禁止回流调参。
- [443](FE_F10_443_RESULTS.zh-CN.md)、[444](FE_F10_444_RESULTS.zh-CN.md) 否决单改保持，原 82 份误放全部含直接动作。[445](FE_F10_445_RESULTS.zh-CN.md) 给出离散历史上限。
- [446](FE_F10_446_RESULTS.zh-CN.md)、[447](FE_F10_447_RESULTS.zh-CN.md) 使用连续特征的独立判据。只调整训练正样本，及时请求 2 → 6，及时动作 0 → 2，误请求和误动作保持零，声学 40/160、联合 0/160。两臂与原 434 时序不同。新增动作均来自较强语音，弱声 0/80，未达原验收。未将保相与独立判据组合。
- [409](FE_F10_409_RESULTS.zh-CN.md) 的 AEC 独立评价仍未通过，本轮未重新测量。后续需处理弱近端停声证据、前后窗中频以及独立背景验证。未经授权不接设备。

## 本地核验

在解包目录根执行以下命令。校验清单覆盖本包研究源码与证据。下列脚本只复核所存指标和一个固定 C 向量，不代替重跑声学实验。

```sh
sha256sum --check --quiet SHA256SUMS
gcc -std=c11 -Wall -Wextra -Werror -O2 -ffp-contract=off tests/research/f10_reference/digit_actionable.c -o ./digit-check
python3 -c 'import struct, subprocess; h=struct.pack("=33d",*([0.]*16+[1.]+[0.]*16)); row=lambda x: bytes([2])+struct.pack("=16d",x,*([0.]*15)); assert subprocess.check_output(["./digit-check"],input=h+row(0)*5+row(1))==bytes([0]*5+[3])'
python3 -c 'import json; d=json.load(open("docs/research/frontend-evolution-v1/FE_F10_447.results.json"))["development"]; assert d["checked"]==105600 and len(d["rows"])==160; print(d["overall"])'
```

完整重放需要基线仓、对应的工作区源码、GCC、CMake、Python 和 NumPy，按各 results.json 的 builds、command 重建工具。参考 [434](FE_F10_434_RESULTS.zh-CN.md) 的清单获取指定 FSDD 压缩包。第 441 批记录了消毒程序路径相关的摘要限制。包内不含录音、缓存程序、设备数据或完整 Git 仓。第 442 批为固定评价，后续不可作为开发输入。

## 验证边界

本轮主机回归 MDF、NLMS 各 66 项，单麦各 61 项。第 447 批的 105600 跳为两臂同一组 160 份视图，各 330 跳。Cortex-A7 判据对象 text 584 B、单步静态栈 8 B、每路状态 ≤ 48 B。模型和主机特征提取另计。板端声学、时延、功耗及长稳均未测。本地研究交付与 Provider reviewing 归档分别核验。

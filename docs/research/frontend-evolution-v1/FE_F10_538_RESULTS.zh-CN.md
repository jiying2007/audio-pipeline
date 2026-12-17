# FE-F10-538 独立研究后级与双麦 WAV 回放

**可在 Linux 主机上直接做 529 与 537 的离线对照。** [使用说明与 C 接口示例](../../../tests/research/f10_reference/portable/README.zh-CN.md) · [冻结合同](FE_F10_538_PLAN.zh-CN.md) · [源码和实测身份](FE_F10_538.results.json) · [原算法声学结果](FE_F10_532_537_RESULTS.zh-CN.md)。

交付包位于当前工作区 `build/fe538/F10-538-Linux.tar.gz`，SHA256 为 `e76b271711105743de7d2b13e821001f64a451103f965f378d76ad6fc8542751`。构建目录不进入版本控制，清理前先保存本地包。包内有源码、Apache 2.0 许可、主机工具和静态库、ARMv7 静态库及文件校验清单。没有录音、测试语料、AISpeech 或仓库凭据。

## 接入范围

新增独立 CMake 工程、每流 C 接口及离线 WAV 入口。输入为同步 16 kHz PCM16 双麦和单声道参考。播放缺席时明确传入 --no-render。回放默认 529，537 需显式选择。Python 负责回声消除和双麦频谱前级，C 后级每次收 256 样点，已有前级及后级各延迟 256 点。离线程序补齐最后一跳、再送两跳零并裁去头部延迟。接入已有前级时应按头文件给定的时序送入数据。每流创建一次，回调内不分配内存。两个静态库导出同名 API，每个程序只链接一个。

## 验证结果

|项目|529|537|
|---|---:|---:|
|Host 对原记录逐条相同|175/175|175/175|
|ASan/UBSan 对原记录逐条相同|175/175|175/175|
|ARMv7 QEMU 对原记录逐条相同|175/175|175/175|
|相对 Python 最大差|1 LSB|1 LSB|
|每流状态|40,384 B|40,400 B|

直接编译和 CMake 构建均核对原 175 例记录，消毒器使用独立编译。对比每例输入、输出、Python 参考摘要、样本数、误差及状态。包内主机工具摘要与测试一致，所附两架构静态库与 CMake 构建一致。ARM 使用 Linaro GCC 6.3.1 Cortex-A7 hard-float、QEMU 用户态仿真。两架构分别通过两个流测试，包括重置、隔离、非法长度及缓冲重叠。原研究库 MDF、NLMS 各 66 项通过，Python 专项及 WAV 合计 33 项通过。

仓库外独立解包后通过 SHA256SUMS、源码构建和两个流测试。重建和预编译工具分别通过三个 WAV 测试。非零播放测试使用种子 538、96 点回声延迟、16,257 点输入、最后一点脉冲，两个模式均与原独立程序配合同一前级逐样点一致。测试覆盖 1、256、257 点文件和错误格式、不同步长度、已有输出拒绝。此处验证封装和补偿，不是独立声学测量。

## 仓库内复现

```sh
cmake -S tests/research/f10_reference/portable -B build/fe538 -DCMAKE_BUILD_TYPE=Release
cmake --build build/fe538 -j 4
F10_BUILD=build/fe538 python3 -B -m unittest tools.codex_assets.test_f10_wav
```

如已有原回放程序，可将 F10_ORIGINAL 指向含 port529/gain 和 port537/gain 的目录。三端复测沿用 [537](FE_F10_532_537_RESULTS.zh-CN.md) 及 [529](FE_F10_526_531_RESULTS.zh-CN.md) 的 f10_pending_check 命令及原输入角色。将 gain 指向对应主机 f10_run，gain-arm 指向静态交叉构建的 f10_run，gain-san 用相同模式宏额外加 AP_F10_LIBRARY，编入 portable/runner.c 并加入 f10_guard.h 所在包含路径。未修改声学门槛或接入产品。原开发结果仍为 129/160。物理资源、独立实录和对 AISpeech 的胜出证据未新增。

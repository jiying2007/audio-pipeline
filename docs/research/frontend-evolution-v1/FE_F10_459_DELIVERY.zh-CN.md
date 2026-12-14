# F10 研究交付 · 第 459 批

**第十批原开发范围三条路径分别通过。扩展验收未通过。** 交付为可独立构建的双麦研究实现和原三方向证据，不能作为产品发布或切换依据。

## 使用入口

解包根目录下运行下列命令。Linux GCC、CMake 3.16 及以上、Python 3 和 NumPy 已验证。纯 C 构建及 CTest 不需要 NumPy。

```sh
sha256sum --check --quiet SHA256SUMS
cmake -S tests/research/f10_reference/online -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 2
cmake -E chdir build ctest --output-on-failure
python3 -B tools/codex_assets/f10_online_check.py build/f10_online
```

[双麦 WAV 使用说明](../../../tests/research/f10_reference/online/README.zh-CN.md) 包含校准、旁路及输入输出格式。活动模式需静止和运动背景各一秒。包内不包含音频。对已有真实录音的操作由使用者决定。

## 验收与限制

|验收项|结果|证据|
|---|---|---|
|NLMS 已知参考缺口|两通道五种长度 10/10 组|[原合同复验](FE_F10_450_RESULTS.zh-CN.md)|
|因果保护|20 个原场景、4 个干扰、16 个压力条件通过|[额外压力](FE_F10_455_RESULTS.zh-CN.md)|
|单流 C 双麦运动|原窗 4/4，语音 4/4，失活 6/6|[单流验收](FE_F10_458_RESULTS.zh-CN.md)|
|全流控制与数值|每路状态 61216 B，主机与 Cortex-A7 仿真 52800 跳相同|[数值与资源](FE_F10_457_RESULTS.zh-CN.md)|
|构建与格式|两次空目录构建复现，尾帧与拒绝覆盖检查通过，主机回归 254/254|[交付核验](FE_F10_459_RESULTS.zh-CN.md)|
|独立录音|60 段形成 240 份测试视图，五项 80/240，联合 2/240，弱声联合 0/120|[独立评价](FE_F10_453_RESULTS.zh-CN.md)|
|独立参考缺口|EV2 单次和重复各 3/5，2 帧和 3 帧组失败|[固定复测](FE_F10_455_RESULTS.zh-CN.md)|

[研究证据说明](FE_F10_456_DELIVERY.zh-CN.md) 和[归档回执](FE_F10_456_RECEIPTS.json) 记录第 437 至 456 批。证据包内运行 `python3 -B tools/codex_assets/f10_delivery_check.py --scope original` 复核原先三条路径的存档结果，退出码 0。去掉参数按扩展条件核验，退出码 1。缺失或错误记录退出码 2。第 457 至 459 批另行编译和测量，未修改既有评分或验证输入。小型源码包仅提供独立构建和格式测试，不含整套历史证据。

新增单流 C 接入了双麦特征和判据，不依赖 Python 逐跳控制。AEC 与保护使用独立研究路径，没有将三者串接成产品管线。真实设备时延、功耗、热和长期稳定性未测。保留 AISpeech 和 QIVW 现状。新独立评价须保持样本隔离，不得按这批失分样本调参。

## 交付身份

- 双麦源码包 `F10-459-online.tar.gz` 的 SHA-256 为 `23cfd0a6f727be2043d1114572620fcfba64e26a89e839c93792f6e698346b3d`。
- 第 457 至 459 批已由 Provider 归档为 reviewing，persisted=true，项目回读条目 `provider-250a3d629a5fb92c5a92a0ba704ebd8fac4e52eda46f5816c55ffce5e1445687`。
- 归档不代表 owner 审核或设备放行。

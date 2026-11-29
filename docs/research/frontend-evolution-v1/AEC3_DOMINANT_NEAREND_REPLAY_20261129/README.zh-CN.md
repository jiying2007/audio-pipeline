# F07-LT3：近端 detector 的残余回声来源被动重放

关联 #984 / #657；#980 已关闭。方法冻结提交 `5805ae6c249413b489da0345dcbb12afae437622`，方法 SHA-256 `17853e2d96c75f9fd8e933e6bee78b0004014b280911bf38e4a45cfcb7d9afc5`。冻结源是 #980 的单一已披露 mono p1 开发条件（非独立数据），不调用原生 DSP、不读目标 PCM 评分、不搜索阈值、不使用 F05 reserved。

源证据：完整科学包 SHA-256 `7069cabd592baefe6df7ff06b7499124afbb4390e7598a2eea917386d0fda0f9`；原 neutral trace SHA-256 `108028c34a74f8980978e1564104daed63f95f829b8c1c50e68e04a8effe8f33`。验证原件、8 个源码文件及原封存 parser 后，使用 source-default binary32 累积/比较，先完整复现 4,000 个原始布尔状态，再只重放一次现有 `use_unbounded_echo_spectrum` 输入切换，保持所有阈值、时间常数和已有频谱不变。

| 指标 | Unbounded | Bounded |
|---|---:|---:|
| 全段近端 active | 790/4000 | 790/4000 |
| 主支撑 active | 0/451 | 0/451 |
| 主支撑 onset 条件 | 11 | 11 |
| 主支撑 max trigger | 7 | 7 |
| 主支撑 exit 条件 | 236 | 236 |
| 状态变化 | — | 0/4000 |

**NO_PRIMARY_STATE_CHANGE_ON_FROZEN_INPUT_NO_PROMOTION**。独立 NumPy float32 累积及计数复算严格匹配 4,000 个状态。另行检查原始 uint32 频谱，bounded/unbounded 全 4,000 个向量、260,000 个字完全相同，主 451 块无有效输入暴露。这不是对有实际 bounded/unbounded 差异条件的否定，也不能证明真实双讲标签、增益或音频改善。残余估计器使用前一块近端状态，冻结输入不能重算闭环反馈。此条件下停止该开关，不做阈值扫参或新增声学调用。

## 回执与复现

- [冻结结果](result.json) SHA-256 `f253c132bdfca0421de77c910a2b76158180bc04ff3b6371f4edbf83bfdd851d`。
- [独立复算](independent-readback.json) SHA-256 `ce082243bd4ff482ec200b2bc846ab2ee524ae88853f6775234a85a6e309db2a`；实际独立 reader SHA-256 `b0b101e9e7416d2e5b53c2ed5414e571fc3d86c7b65e5aa250e9f3fb3008a811`，保存在同一项目原件库。独立读回无 native/DSP。
- 在 Python 3.11+ 的受控环境执行 `python -B tests/validation/frontend_evolution/aec3_dominant_nearend_replay.py --self-test`，只进行边界与负例测试。冻结科学重放只允许首次执行时使用 `--archive <原 #980 完整科学包> --output <全新 result.json>`；已取得结果后仅进行 byte-only readback，不重复声学实验。
- 下一步仅在另行冻结的独立开发条件确有不同频谱、或有充分证据支持新的结构时进入新实验；不使用本例选阈值、晋级或声明 SSC305 资格。

本结果不声明完整 CI 或 main 合并完成。现有工程/评分、数据准入、发布和工作流不修改。

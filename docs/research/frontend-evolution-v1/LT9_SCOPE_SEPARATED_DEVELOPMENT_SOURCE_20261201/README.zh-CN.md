# LT9：范围分离的新开发语音来源准备

#996 / #657，后续实际路径研究的独立 source-only 任务。冻结源码 `47c34afb171508e3e933abb5f820ff87771f9bcc`；一轮准备和一轮独立回读真实成功。原 F05 完整保管包 352999000 B / SHA256 268df36ff7335d87eb9472531245b15f7f751835d70a635c8fa25ac5e8560bdc，恢复其中原 dev-clean.tar.gz 337926286 B / SHA256 76f87d090650617fca0cac8f88b9416e0ebf80350acb97b343a85fa903728ab3，MD5 42e2234ba48799c1f50f24a7926300a1；无外部重新下载或替代来源。

已知24位说话人排除不变；原F05历史可见范围审查与 LT4–LT8 已记录角色，以及本次 GitHub 默认分支索引、issue 文本和文件名前缀查询，限定本次范围分离。按数值 ID 固定选择3576、3752、3853、5338，每人按章/句最前4个原FLAC。源角色 DEVELOPMENT_ONLY_SCOPE_SEPARATED_NOT_BLIND；未覆盖未知远端、私人历史、未保存结果，不能称为全球未曝光、独立 holdout 或真实双麦/房间数据。

## 实际结果
- 16/16 原始 FLAC、16/16 完整原生 PCM STREAMINFO MD5、4/4 固定64000样本窗、3/3原许可/来源 notice 均通过独立回读。
- 原完整 PCM 2,834,160 samples / 177.135 s，统一 16 kHz 单声道 PCM16；四个4秒窗合计16秒，均在第一条原句内，没有人工跨句串接。没有重采样、归一化、补零或按能量选择。
- 每个 reader 仅显式提取16个固定原FLAC和3个notice；压缩归档完整流式运输不等于解码保留语音。未读取保留说话人的单独波形、历史评分、确认或F05素材；0次候选执行、DSP、ASR或参数搜索。
- 实际 primary 3.8880秒；独立 byte-only 1.6238秒，0次新 codec。源选择、完整 PCM、窗跨度、原始许可和实际 FFmpeg 身份留存。
- 完整证据包8778254 B、51个普通文件；SHA256 9be49fc9812c8146a2e7ccc3a33b7985d0c2e6166cbad216112c8cf39f8b9980。持久Library副本再次恢复、逐50个payload核验。原结果 SHA256 809cf0a80244ecf318b14fad40a798aae3191c342e742e4d2e1d31f28d494c26；独立回执 710d26d7b61ca2b2586c8e4a46b4c3e32c87d47b4b49a270dbb2f6eff308ae8b。

结论 PASS_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_ONLY。仅准入范围分离的新开发来源，不批准声学运行或算法晋级。后续实际路径模型和候选比较须另立冻结合同；不把源准备等同于独立验证。LibriSpeech 原数据 CC BY 4.0，完整原始 notice 和派生说明保留于私有原件包；公开 Git 不放音频。生产SDK、参数及门禁未修改。

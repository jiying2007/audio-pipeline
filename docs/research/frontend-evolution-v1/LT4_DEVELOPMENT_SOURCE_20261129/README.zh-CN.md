# LT4 双讲近端保护：固定开发数据准备

#986 / #657。方法冻结 `ae31c301a472d1df0b422459e391c4890a4ab46e`（SHA-256 fb1aad005292b5aac162be98a067a4e7898b6389fb0048b6db7c8d69514f7a1f）。仅复用已准入的 spatial-offset8 中原有 development 角色两对说话人：1673/1919、1988/1993；不读取 offset8 confirmation 或 F05 reserved 音频，不重定义任何旧角色。与 F07 说话人分离，但曾用于 spatial development，不是全局未见数据、盲测或产品资格。

实际来源是成功的受保护 main `478fc34d1ef86099d4c9a9303d7dea0dbf678690` / Verify 46204485236 / Artifact 15286864493。470179481 B 外层 ZIP、内层 CAS、manifest、独立冻结准入摘要均通过。只解压来源元数据及25个开发子集对象（16 原 FLAC、4 个旧 4s 窗口、5 个许可/来源说明文件）。16 次独立无损解码复现冻结完整 PCM SHA 和帧长。四个冻结窗口逐字节重建。完整原始语音 134.545 秒，4 个截取窗口 16 秒；不是新合成音频，也未产生新的声学结果。

[机器结果](result.json) SHA-256 3f685297e8f173ef017c8bc8b06a20c02ebd26c756ab2d5670bbc1e6eba84795；[独立回执](independent-readback.json) SHA-256 5f8d6bb3c1f4732b57bd25f8dfe6da339d29124439b12d3d241d4ee37c6a6971。私有仅开发数据包 6178772 B / 45 成员 / SHA-256 2cb08ccd9a3144b268e3a0bf301e5890143b070074420bbd254ba10b5e0428ea，全成员独立读回完成。原始 FLAC、PCM、许可与来源说明仅在私有包保留，不上传仓库音频。

独立检查不再次调用解码器或 DSP：复核 FLAC STREAMINFO（16kHz/mono/16bit/帧长）、原始与解码字节哈希、四窗口拼接及 tar 每成员。无 F05 或 confirmation 音频访问，未读取旧评分；完整 ZIP/inner 的整体字节哈希涵盖原档案而不解压其确认组。新原生 DSP / 声学评分 / 训练 / 搜参 / 晋升均为0。

本有限执行的 source-only 资格已完成，代码和回执待正式仓库交付；不得当作算法实验完成。下一项必须另行冻结实际闭环近端保护结构、固定比较条件/指标/预算、有效干预暴露与分离的评价角色。现有生产默认不变。

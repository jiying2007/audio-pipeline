# FE-F10-524 未压缩长窗历史

523 三端同在 499 出现 924 LSB 偏差，结果 70b2896417010fc2cc4a2bc6acb5f2cefad8f130a649006b91093956ac3e3b11。冻结 C e0c21fbb3e2a7ad5cd6a56730b32f18b43b629f8a066f9a7e1e34c97d7bb14a0 和差分工具 8467f632cd2f5183287978c1d0ae665fe868f2a52be0792a702f672273da0f86。假设历史截位导致弱分数跨零，仅去掉 AP_FE_HISTORY_BITS 恢复 float 历史。继承 [523](FE_F10_523_PLAN.zh-CN.md) 全部输入、预算、角色和验收，另用 499 单例比较两种历史下分数符号与误差位置。

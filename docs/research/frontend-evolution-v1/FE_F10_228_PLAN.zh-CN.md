# FE-F10-228 NLMS 修正状态与静态栈核算

基线 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b。复用第 186 批 Cortex-A7 工具链和参数，固定第 187、223、227 批生成的私有 cycle.c。测量方法独立，不用于批准声学候选。每组只移除主机回放入口和自检，暴露 prepare_reference、correct_output、advance_correction，保留同一 ENERGY 实现。单独导出 correction_t 实例，不含 AEC 状态及 span。列出对象 text 与每个函数自身静态栈，调用未链接，禁止外推线程峰值。

假设 223 投影相对 187 不增加 correction_t，227 相对 223 增加 3072 字节，点积次数不变。每版两次编译逐字节比较对象和栈报告，单次 40 秒。校验源哈希与错版拒绝，主机四组回归，不运行设备。

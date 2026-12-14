# FE-F10-13 ARM 附录

追加 ARM 适配检查。在 Cortex-A7 NEON 严格 Release 下，两后端均在 test_sync_observation_time.c:395 报 maybe-uninitialized。固定间隔 40、100、130 均为正，旧 GCC 不能证明循环一定执行。仅初始化该测试循环局部事件，不移除任何断言或告警。重编两后端并复测时间观测、漂移与已知路由。

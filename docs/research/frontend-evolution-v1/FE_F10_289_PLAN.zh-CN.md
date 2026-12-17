# FE-F10-289 衰减保护 ARM 对照

固定 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b，269 源 b3b4824c032307895cee89fdd3163557ec1a48c9ea83b65147e7b2100739764b 和 286 源 c997ed631ef1a5aaef4d420d07dc24e5adadb7696483820d7e68c0d0040e199c。沿用 282 的 Linaro GCC 6.3.1、Cortex-A7、hard float、O3 及静态对象口径。假设历史能量替代标记不增加单实例和 stream_step 自身栈。保持 80000 字节上限，单列 text 增量。每配置 180 秒、各两次编译 40 秒、对象和栈清单逐字节一致，四组主机。无设备操作。

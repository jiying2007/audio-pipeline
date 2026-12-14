# FE-F10-195 二样点残差判据的 ARM 成本

基线 7992af30c8da8d1b2fe5a908d2c71b57daea9b6b。固定 160、193、194 三份生成 C 源 SHA256 分别为 43d3736f9140051ae3fc0b072c7d25ab11684b1a1312bba422a35dd88e43eb08、f1777427dbf725af35aedaf5becc264f893d7c0de9b309028da7dfde1f93c43f、9972e26d1475dbd7f4bb8621ea30cd0828a22e4e5b404d3016af2543fa0960a4。独立于声学结论，假设仅重读既有 pending 的新判据不增加每流状态及 stream_step 静态栈。按第 161 批 Linaro Cortex-A7 配置比较 MDF、NLMS 的对象 text、静态实例大小和该函数自身栈；先复核基线，原每流 80000 字节上限不变。每组两编并比较对象和栈报告，配置 180 秒、单次编译 40 秒。只作静态成本评估，主机双后端回归独立。

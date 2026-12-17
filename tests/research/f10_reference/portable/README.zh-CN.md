# F10 研究后级与 WAV 回放包

基于 audio-pipeline e2a8eb61588e022c4fc5d68594fa42f75563c655 加 FE-F10-538 研究变更。仅供离线研究与隔离集成。包内不含 AISpeech、设备配置、录音或第三方语料。保留 LICENSE。529 是单声道后级研究对照，537 增加原始双麦高频差分控制，两者的离线前级都使用双麦。两者开发通过均为 129/160，尚未达到替换目标。

## 直接回放

在解包根目录运行。预编译工具用于 Linux x86-64，验证环境为 Python 3.8、NumPy 1.24.4 和 GCC 9.4。建议先校验文件并运行自测。

```sh
sha256sum -c SHA256SUMS
F10_BUILD=host/bin python3 -B -m unittest tools.codex_assets.test_f10_wav
python3 -B -m tools.codex_assets.f10_wav mic.wav out529.wav --build host/bin --render render.wav
python3 -B -m tools.codex_assets.f10_wav mic.wav out537.wav --build host/bin --render render.wav --mode 537
```

mic.wav 为 16 kHz、16 位有符号 PCM、左右双麦。render.wav 为同采样率、同长度、同步的单声道播放参考。确认没有播放时使用 `--no-render` 代替 `--render render.wav`。输出为同长度单声道 PCM16，路径必须尚不存在。前级用 Python/NumPy 做稀疏回声估计、历史 FIR 校正和双麦频谱处理，后级调用本机 C 程序。整段载入内存，适合短录音。末尾补齐并额外送两跳零，裁去前 512 点延迟。仅将可信本地构建目录传给 --build。

## 从源码构建

```sh
cmake -S tests/research/f10_reference/portable -B out -DCMAKE_BUILD_TYPE=Release
cmake --build out -j 4
ctest --test-dir out --output-on-failure
F10_BUILD=out python3 -B -m unittest tools.codex_assets.test_f10_wav
cmake --install out --prefix "$PWD/local"
```

CMake 3.16 至 3.19 请在 out 目录执行 `ctest --output-on-failure`。无需父工程。源码中的其他 Python 模块仅作为前级依赖，历史评价数据和运行环境不在包中。

## C 接入

包含 host/include/f10_guard.h。每个可执行文件只链接同架构的一份 libf10_guard_529.a 或 libf10_guard_537.a 以及 libm。armv7/lib 提供 Linaro GCC 6.3.1、Cortex-A7、NEON VFPv4、hard-float 静态库，仅做过 QEMU 验证。接入前核对 ABI。完整 AEC 前级仍需外部提供。每流独立创建，禁止并发操作同一实例。

```c
#include "f10_guard.h"

int run_one(f10_guard *s, const int16_t *mono, const int16_t *ref,
            const int16_t *left, const int16_t *right, int16_t *out) {
    int dual = f10_spatial_enabled();
    return f10_process(s, mono, ref, dual ? left : NULL,
                       dual ? right : NULL, out, F10_HOP);
}
```

流开始时调用 f10_create 并检查非空，结束后 f10_destroy。断流重启时调用 f10_reset。每跳各通道 256 点，mono 是已延迟一跳的前级输出，ref 和 537 的原左、原右为当前输入跳。输出缓冲区与输入分离。没有播放时 ref 传全零。后级启动首跳静音，增加 16 ms，整链共 32 ms。处理函数不分配堆内存，状态查询用 f10_state_bytes。错误长度、空指针及输出与输入重叠返回 -1，状态不前进。回退时重新链接 529，按相应通道约定重建流。无需变更生产配置。

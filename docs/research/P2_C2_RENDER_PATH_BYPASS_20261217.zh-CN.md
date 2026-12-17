# P2-C2：静音 render 路径透明候选（2026-12-17，远端 aiot22）

> 结论先行：把 C1 的 `capture_only` 限制改为**按 trace 判定远端是否激活**后，`stress-nearend-silent-render` 从 −230.9 dB 恢复到 0 dB 改善、lag 0；三 seed 的极端违规用例数从 1/1/1 降到 0/0/0。但**草稿门槛违规仍为 4/5/4**，p10 由 BF 用例绑定，未改善。候选仍为 Python 研究 shim，默认 OFF，不进产品。

- 前置：[P2_C1_CLEAN_BYPASS_20261217.zh-CN.md](P2_C1_CLEAN_BYPASS_20261217.zh-CN.md)、[P2_C4_RESIDUAL_ATTRIBUTION_20261217.zh-CN.md](P2_C4_RESIDUAL_ATTRIBUTION_20261217.zh-CN.md)
- 脚本：`docs/research/baselines/20261217-smoke/clean_bypass_proc_v2.py.txt`（sha256 `128fdc4d5ab5a30baf333cc13cf5e7c96d40afb17891f18d4c89f844007f62bb`）
- 证据：`docs/research/baselines/20261217-smoke/c2-gate-{1307,2307,3307}.json`
- 绑定：`processor_sha256=128fdc4d...`、`source_revision=clean-bypass-c2`、policy `validation-baseline-draft-v1`（远端临时区，未入库）

## 1. 改动（相对 C1 仅一行语义变化）

| 项 | C1 | C2 |
|---|---|---|
| 触发路径 | 仅 `capture-only` | capture-only 与非 capture-only 共用 |
| 远端判定 | 隐含为“无 render” | 遍历全部 trace 帧，`far_end_active == 0 && double_talk_active == 0` |
| 噪声底 | mic 帧 RMS p20 ≤ −55 dBFS | 不变 |
| 行为 | `processed = mic PCM` | 不变 |
| trace | 首帧注入 `clean_bypass_active`、`algorithmic_latency_ms=0`、p20 | 不变，另打印 `far_or_doubletalk_active` |

trace 实测（1307，各 400 帧）：

| 用例 | `far_end_active` 帧 | `double_talk_active` 帧 | 是否触发 |
|---|---:|---:|---|
| `stress-nearend-silent-render` | 0 | 0 | ✅ 触发 |
| `aec-farend` | 388 | 113 | ❌ 不触发 |
| `stress-doubletalk-quiet` | 396 | 0 | ❌ 不触发（far_end_active 已挡住） |

⇒ 静音 render 不会被误判为“有远端语音”；真实远端/双讲仍被挡住，**没有引入回声泄漏路径**。

## 2. 三 seed 结果

| 用例 / 指标 | seed-1307 | seed-2307 | seed-3307 |
|---|---:|---:|---:|
| `stress-nearend-silent-render` 改善（C1 → C2） | −230.905 → **0.000** | −230.978 → **0.000** | −230.844 → **0.000** |
| 同例 `near_si_sdr_db` | 235.281 | 235.280 | 235.277 |
| 同例 `output_alignment_samples` | 0 | 0 | 0 |
| `near_si_sdr_improvement_db < −100` 的用例数 | 1 → **0** | 1 → **0** | 1 → **0** |
| 草稿门槛违规数 | 4 → 4 | 5 → 5 | 4 → 4 |
| `p10_near_si_sdr_improvement_db` | −19.7943（不变） | −19.9420（不变） | −19.6376（不变） |

C1 已触发的 `clean-capture`、`vad-nearend` 在 C2 保持 0 dB 改善 / lag 0。

## 3. 为什么全局门槛没动

- 聚合 p10 的绑定例是 `stress-bf-offset-1/3/5` 与 `bf-offaxis`（−12.5~−26.2 dB），不是静音 render 的 −230 dB；删掉一个极端离群值不改变 p10。
- 纯噪段负抑制仍只出现在 BF 用例；VAD FPR/F1 仍由噪声/双讲用例绑定。
- 与 [P2_C4](P2_C4_RESIDUAL_ATTRIBUTION_20261217.zh-CN.md) 一致：**C2 只关闭 P2-C4 第 1 条线，AGC/NS 与 VAD 两条线仍未动**。

## 4. 落地约束

- 仍为 Python 研究包装器，不修改 `src/`；仓库内以 `.py.txt` 保存证据，执行前需复原为 `.py` 并 `chmod +x`。
- 进入产品前必须补：C 实现、`ap_config_t` 默认 OFF 字段、迟滞/最短保持时间、单测、配置校验、实机 CPU/P99/RSS 与盲态 holdout。
- 本次**不**改变选择规则、目标函数或 promotion 状态；不得据此把透明通路默认打开。

## 5. 证据绑定

| 文件 | sha256（完整报告，远端临时区） |
|---|---|
| `v2-gate-1307.json` | `ba556c8dd7993374ed76ff8de3ba107617890934d136ba374292db6dfc725897` |
| `v2-gate-2307.json` | `c87d946a5538cc0cee6f95c4c5dfaf6793d4ca55ab3bab68acd1974ae378dd89` |
| `v2-gate-3307.json` | `42090bc9472ca5fe76679bc677d74047a935f56b27984280213a8d546833a8e4` |

复现：

```sh
python3 -B validation/tools/run_validation.py \
  --corpus /work/aiot03/workbuddy/tmp/corpus-1307/corpus.json \
  --policy /work/aiot03/workbuddy/tmp/validation-baseline-draft-v1.json \
  --dataset-lock validation/datasets.lock.json \
  --processor /work/aiot03/workbuddy/tmp/p1tools/clean_bypass_proc_v2.py \
  --output /work/aiot03/workbuddy/tmp/v2-gate-1307.json \
  --evidence-manifest /work/aiot03/workbuddy/tmp/v2-gate-1307-evidence.json \
  --source-revision clean-bypass-c2
```

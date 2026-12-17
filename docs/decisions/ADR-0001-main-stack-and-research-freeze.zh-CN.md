# ADR-0001：研究冻结与主栈收敛（2026-12-17）

- **状态**：提议（Proposed），待负责人签批
- **依据**：`audio-pipeline-全面审查报告-20261217.md`（HEAD `f91cb92`，v2.3.67）
- **范围**：研究线治理、主栈选择、P0 退出条件

## 背景

截至 `f91cb92`：

- 两条并行研究线：F10（`tests/research/f10_reference` + `tools/codex_assets/f10_*`，批次 9→538，487 份结果文档）与
  acoustic_lab 整链（`research/acoustic_lab`，CHAIN 101→125，24 份轮次文档）。
- F10 开发门槛停在 129/160（517–538 批）；CHAIN 最新 142/160，新背景 66/160。
- 两条线的候选均未接入 `src/`；产品默认 `ns_floor=0.12/0.18`、`aec_mu=0.22/0.18`、`limiter=-2 dB` 未变。
- 全仓 5,955 文件 / 4.62M 行，`src+include` 仅 7,011 行；过程:产品 ≈ 657:1；70 个 workflow / 334 job。
- 160 个开发视图中的 31 个失败视图自 520 批起持续存在（见 `FAILURE_TAXONOMY_20261217.zh-CN.md`）。

## 决策

### D1 冻结新研究批次
- **F10**：不再接受批次号 `>= 539` 的新结果文件（`FE_F10_<n>_*` / `FE_F10_<n>.*`）。
- **acoustic_lab CHAIN**：不再接受轮次 `>= 126` 的新文档或数据（`CHAIN<n>.*` / `chain<n>.json`）。
- 已有研究目录保留只读；历史证据不重写。
- 例外：PR 带 `freeze-override` 标签（由负责人添加）时放行，须在 PR 描述写明对应 P1–P4 阶段任务。
- 落地：`scripts/research_freeze_guard.py` + `.github/workflows/research-freeze-guard.yml`。

### D2 主栈 = `research/acoustic_lab`
选择理由：
1. 有完整 C 整链接口（`enhancer_create/process`、`render_cache_*`），可直接评估接入 `src/` 的形态；
2. 有 ARMv7 交叉与 QEMU 数值一致记录、每流状态字节与 `.text` 尺寸数据；
3. 开发集 142/160 高于 F10 的 129/160，且分区 MDF 结构更接近 WebRTC AEC3 的分块频域路线；
4. 开关化程度高（`ACOUSTIC_*`），便于逐项消融。

F10 冻结为**历史对照**，不再新增批次；其 `FE_F10_*` 结果仅用于对照表引用。

### D3 研究→产品准入（三道门）
1. **离线门**：开发集全部达标 + 固定公开集不退化；产出 1 页结论 + 1 个摘要 JSON（≤64 KB），明细证据外置。
2. **集成门**：接入 `src/` 默认 OFF；Host / ASan+UBSan / ARMv7 QEMU 三端数值一致；ctest 含声学回归。
3. **实机门**：SSC305 实机回放 + 真实通话 + QIVW；CPU/P99/RSS/温度/时延守冻结预算；一键回退演练通过。

### D4 过程减负
- 新增证据文件进主仓的单文件上限 64 KB；超过则放独立证据仓/发布产物。
- 新增 workflow 须说明为何不能用 `verify.yml` 的 impact 路由复用；现有 70 个工作流的瘦身方案见 ADR-0002（提议）。
- 默认参数变更必须绑定候选编号与实验记录（`ap_pipeline.c` 注释 + 对应文档链接）。

### D5 角色（待填）
| 角色 | 姓名 | 职责 |
|---|---|---|
| 研发负责人 | TBD | 冻结令、ADR、Go/No-Go |
| 算法 owner | TBD | AEC/RES、NS、BF、AGC/VAD 候选 |
| 数据/评测 owner | TBD | 数据三层、指标脚本、基线表、盲测 |
| 产品集成 owner | TBD | `src/` 接入、ABI/状态、默认切换、回退 |
| 实机测试 owner | TBD | SSC305、QIVW、资源、现场采集协调 |

## 后果

- 正面：停止在 160 视图上继续产生 0.001–0.08 dB 级批次；研究资源集中到一条可接入产品的栈；仓库增长受控。
- 负面：F10 的既有开关与文档不再演进；需在 P1 把 F10 的关键反例迁入统一评测脚本，避免丢失。
- 风险：`tests/test_research_ci_boundary.py` 断言活跃 workflow 数 `>= 60`，瘦身必须先改测试（见 ADR-0002）。

## 退出条件（P0）

- [ ] 本 ADR 签批，D5 角色填实；
- [ ] `research-freeze-guard` workflow 在 main 生效并实测拒绝一个新批次样例 PR；
- [ ] `FAILURE_TAXONOMY_20261217.zh-CN.md` 与 `BASELINE_20261217.zh-CN.md` 合并；
- [ ] 两条研究线的新批次 PR 在 CI 被拒（或带 `freeze-override` 标签）。

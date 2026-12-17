# ADR-0002：CI 工作流瘦身提案（2026-12-17）

- **状态**：提议（Proposed），未执行
- **现状**：`.github/workflows` 共 **70** 个文件、约 **334** 个 job 块；触发：`pull_request` 52、`workflow_dispatch` 49、`push` 24、`schedule` 7、`workflow_call` 9；6 个依赖 `self-hosted`。
- **约束**：`tests/test_research_ci_boundary.py` 断言活跃 workflow 数 `>= 60`；任何删除/归档必须先同步修改该断言，并在 PR 中给出理由。本提案只做分组与建议，不直接改文件。

## 1. 建议保留（14 + 1 新增）

| 文件 | 角色 |
|---|---|
| `verify.yml` | PR 总入口（impact 路由） |
| `ci.yml` / `quality.yml` / `audio-quality-gates.yml` / `resource-gates.yml` | 产品 build / test / sanitizer / 资源门 |
| `lab-user-mode.yml` | 实验室模式复用入口 |
| `hosted-aec-real-validation.yml` / `hosted-real-validation.yml` | 公开/真实语料验证 |
| `validation-grade.yml` | 手动验证级（含 self-hosted） |
| `nightly.yml` | 定时回归 |
| `codeql.yml` | 静态扫描 |
| `hil-soak.yml` | 手动 HIL（self-hosted） |
| `trusted-runner-readiness.yml` | runner 就绪检查（手动） |
| `ci-toolchain-image.yml` | 工具链镜像 |
| `research-freeze-guard.yml`（新增） | ADR-0001 冻结门 |

## 2. 建议归档/合并（56 个）

| 分组 | 数量 | 文件 |
|---|---:|---|
| `research-*` | 18 | `research-branch-gc.yml`, `research-candidate-blind-qualification.yml`, `research-candidate-blind-resume.yml`, `research-cross-source-transfer-ratio-synthesis-v1.yml`, `research-dechorate-ground-truth-diagnostic-v1.yml`, `research-dechorate-source-qualification-v1.yml`, `research-development-dataset-source-vetting.yml`, `research-i011-ns-noise-reference-scale.yml`, `research-i020-vad-weak-start-requires-blend-blind-resume.yml`, `research-i020-vad-weak-start-requires-blend-blind.yml`, `research-i020-vad-weak-start-requires-blend-v1.yml`, `research-matched-gain-chain-capture-contract-v1.yml`, `research-matched-gain-chain-factor-plan-lab-binding-v1.yml`, `research-matched-gain-chain-factor-plan-resolution-v1.yml`, `research-matched-gain-chain-factor-plan-v1.yml`, `research-optimization.yml`, `research-source-authority-v2-qualification.yml`, `research-source-candidate-v2-preflight.yml` |
| `vad-*` | 4 | `vad-hangover-counterfactual.yml`, `vad-operating-point-selector.yml`, `vad-research-conformance.yml`, `vad-strong-weak-refresh.yml` |
| 调参/阶段验证 | 14 | `acoustic-tuning-iteration.yml`, `activity-res-stage-validation.yml`, `aec-motion-tuning.yml`, `agc-bf-stage-validation.yml`, `agc-stage-tuning.yml`, `ami-vad-confirmation-discovery.yml`, `ami-vad-microset-discovery.yml`, `bf-hard-mic-fault-confirmation.yml`, `bf-hard-mic-fault-discovery.yml`, `bf-sensitivity-validation.yml`, `failure-replay-aec-geometry-v1.yml`, `failure-replay-bank.yml`, `ns-stage-tuning.yml`, `stage-validation.yml` |
| 治理/收尾/GC | 9 | `acoustic-candidate-terminal-guard.yml`, `diagnostic-triage.yml`, `e001-hardware-readiness.yml`, `i015-evidence-finalization-contract.yml`, `i015-evidence-finalization.yml`, `program-iteration.yml`, `repository-governance-bootstrap.yml`, `research-branch-gc.yml`, `terminal-branch-gc.yml` |
| 其他一次性/研究 | 12 | `aec-motion-development.yml`, `audio-quality-evaluation.yml`, `dsp-data-research.yml`, `extended-real-automation.yml`, `frontend-research.yml`, `lab-acquisition-smoke.yml`, `pcr02-aec-real-tail-confirmation.yml`, `pcr02-dsp-counterfactuals.yml`, `system-robustness-v1.yml`, `validation-authority-qualification.yml`, `validation-compact.yml`, `validation-extended-real.yml` |

## 3. 执行顺序（P3/P4 之后）

1. 先把被归档 workflow 的触发改为 `workflow_dispatch`（保留可手动复现），观察 2 周无依赖；
2. 同步修改 `tests/test_research_ci_boundary.py` 的 `>= 60` 断言与 `verify.yml` 的 impact 路由；
3. 删除/迁移到 `.github/archived-workflows/`，并更新 `docs/RESEARCH_AUTOMATION.zh-CN.md` 索引；
4. 每次只迁一组，PR 内附"无 job 依赖"的 grep 证据。

## 4. 风险

- 部分测试/文档引用 workflow 文件名（如 `i015`、`i020` 退休测试扫描全部 `*.yml`），删除前需 `grep -rn "<name>" tests scripts docs`；
- `verify.yml` 可能通过 `uses:` 引用 `workflow_call` 文件（`ci.yml`、`quality.yml` 等），这些必须保留；
- 自托管 runner 不可用时，相关门禁应输出显式 `NOT_RUN`，不得默认为通过。

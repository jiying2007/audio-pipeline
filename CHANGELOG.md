# 2.3.67

- Skip ERLE and convergence updates for stale render references observed by SYNC.
- Exclude beamforming from the single-microphone default and reject incompatible
  cached configurations. Respect the internal sample rate limit in the runtime example.
- Restart partial ALSA transfers after queue resets, propagate discontinuities,
  and make the benchmark reject failed frames.
- Add F10 host research probes and recorded AEC validation cases. The extended
  speech and reference-gap evaluations still have failures. No target qualification.

# 2.3.66

- Research validation: bind each report to the exact bytes of the research
  authority loaded for that run, and require the same authority identity when
  reusing a tuning baseline. Custom authority paths and byte changes are covered
  by independent negative controls; historical v1 evidence remains unchanged.
- Validation replay: materialize canonical PCM, preserve role-separated originals
  and byte hashes, and replay the captured canonical invocation. Malformed inputs,
  mismatched corpus identity, overwritten evidence and processor failures are
  rejected. Tiny WAV/raw and same-basename regressions cover the repair.
- Register exact 2.3.66 research reader identities for the version change.
  Public DSP C/H sources, scientific thresholds and historical results are
  unchanged; source registration does not inherit an earlier measurement.

# 2.3.65

- Fail Runtime startup with `AP_ESTATE` when pthread attribute initialization fails, restore stopped state, and never silently discard a requested worker stack size.
- Add CALL/ASSISTANT explicit/default-stack fault-injection regressions, including subsequent successful startup and cleanup. Preserve invalid-stack rejection and existing successful DSP/queue behavior.
- This is a portable error-path repair, not a naturally observed Linux allocation failure, measured audio/resource improvement, release/tag, or physical qualification.

# 2.3.64

- Preserve exact input/output aliasing in the two-microphone beamformer without overwriting delayed input samples or raw next-frame history. Keep disjoint processing byte-identical and public state/API/ABI unchanged.
- Add routing, direction, rate and repeated-frame alias equivalence regressions. This candidate requires its own source admission and protected verification; no acoustic promotion or physical qualification is inferred.

# 2.3.63

- Integrate reference drift credit over the same elapsed capture interval used for the accepted acoustic rate observation, including confidence-rejection gaps. Preserve the exact normal 100 ms arithmetic, smoothing, clamp, feedback and per-observation slip limit.
- Preserve the original tiny drift/route regression and the failed 2.3.62 candidate evidence; use a separate causal correction and exact R7 source registration instead of relaxing the test.
- Retain the dual-microphone health, SAFE evidence lifecycle and CALL/ASSISTANT integration from the 2.3.62 research candidate. Source version changes do not create a release, tag or physical qualification.

# 2.3.62

- Normalize SYNC drift by elapsed capture samples between accepted acoustic delay observations, including low-confidence gaps; preserve the existing normal-cadence arithmetic, smoothing and correction policy.
- Rebuild the drift observation basis after reset, timestamp alignment, disabled tracking/compensation, sample-rate changes and counter rollover so unrelated observation epochs cannot create a rate estimate.
- Retain the existing narrow hard-contamination protection in fixed-direction dual-microphone processing, including LITE and builds without direction tracking. Preserve steady tracking behavior and keep health confirmation independent of steering updates.
- Invalidate unfinished BF health confirmation/recovery across SAFE bypass intervals while preserving confirmed routing and repeated-quality cadence.
- Add explicit `--profile call|assistant` selection to the existing offline processor, with CALL remaining the default and explicit tuning overrides retaining their semantics.
- Add source-bound dual-use replay, complete-output checks and effective-configuration/PCM regressions in the existing Verify workflow. Keep descriptive acoustic observations distinct from quality approval and physical-device evidence.

# 2.3.61

- Make offline PCM processing fail visibly on incomplete S16 samples/channel groups and capture/render read errors, while preserving legitimate render EOF zero-padding.
- Report omitted whole-channel EOF tails without changing default full-frame PCM/metrics output; add `--strict-capture-frames` to reject every partial capture block.
- Propagate immediate and buffered PCM/metrics output failures, close every opened stream on error paths, and validate tuning before opening outputs.
- Test the real processor's 21 I/O scenarios in default and strict modes, with byte-exact nonzero valid-input/tail controls and frozen predecessor error/tail reproduction. DSP algorithms/defaults, public API/ABI and physical qualification authority are unchanged.

# 2.3.60

- Fail the ALSA runtime example when final buffered uplink output cannot be closed successfully, preserving the nonzero exit through cleanup.
- Reject incomplete s16 PCM input samples and bound no-progress file rewinds while preserving valid short-file repetition and nonrepeating EOF padding.
- Add real-stdio positive and negative file-I/O regressions alongside the existing recovery/completion tests; no DSP default, public API/ABI, research threshold or physical qualification change.

# 2.3.59

- Keep Linux Runtime worker ownership through STOPPING until join completes, preventing control-plane tuning validation from reading a still-mutating pipeline without increasing runtime state or changing the public ABI.
- Bound the ALSA example's final completion drain and fail explicitly on dropped or failed outputs; propagate real capture/playback recovery boundaries and preserve partial transfers when suspend recovery retains queued samples.
- Reject overflowing timestamp observations before integer multiplication or rounding, without changing accepted synchronization observations or AEC policy.
- Enforce standalone beamformer tracking build capability and supported resampler frame/rate/channel geometry, with rejection-before-mutation regressions across build envelopes.
- Bind each new native release SDK to the independently verified clean tracked-source SHA and verify that identity through an installed consumer before packaging.
- Preserve absolute GNUInstallDirs paths in pkg-config while retaining relative and multiarch relocation, with real CMake/core/runtime consumers for absolute and mixed layouts.
- Add deterministic regression, sanitizer, boundary and installed-package checks; no acoustic threshold, shipping algorithm default, public ABI, research authority or physical qualification change.

# 2.3.58

- Compile dedicated instrumented libFuzzer core and Linux Runtime libraries, rather than instrumenting only driver entrypoints, without modifying the uninstrumented SDK.
- Validate real internal fuzz coverage counters and exercise pipeline, runtime-command and flight-recorder drivers in CI.
- Derive relocatable pkg-config prefix from GNUInstallDirs, including multiarch lib/<triplet>/pkgconfig, and consume relocated core/runtime packages in CI.
- Build/packaging qualification only; no DSP algorithm, public ABI, thresholds or hardware promotion changes.

# 2.3.57

- Rebase Linux Runtime diagnostic event baselines after pipeline RESET/start so the first new-epoch AEC fault is observable.
- Coalesce input-queue-full worker notifications while retaining saturating aggregate counts and all input rejection metrics; avoid unbounded semaphore wake backlogs.
- Reject 32-bit Flight Recorder pre/post capacity overflow before size_t narrowing, including post-roll trigger addition.
- Add targeted Runtime epoch, 100k queue-full and 32-bit recorder adversarial regressions; no public ABI or DSP acoustic policy change.

# 2.3.56

- Fix Linux Runtime output-slot status ownership and bound command draining so control traffic cannot indefinitely postpone frames or stop checks.
- Correct atomic snapshot publication/read ordering and retry validation without increasing runtime state or changing the 2.x public ABI.
- Preserve independent capture/render metadata gap counts while resetting the pipeline once per combined boundary.
- Add deterministic Runtime interleaving regressions and run all Runtime test families under TSan.
- Reacquire only the same admitted official speech bytes when the historical artifact cache is unavailable, with retained failure evidence and the existing source budget.
- Use one impact-aware decision for Verify enforcement and its failure receipt, including hosted-real results, required skips, cancellations and invalid metadata.

# 2.3.55

- Add exact-preset reference armhf SDK delivery with configuration-bound acoustic replay and resource evidence; do not claim shipping BSP or silicon qualification.
- Separate resource-probe byte-repeat identity from PCM determinism and enforce the conservative combined arena budget.
- Add bounded non-DUT engineering endurance using existing runtime contracts; synchronize deployment and docs-only gate guidance.

# 2.3.54

- Fix release-governance auditing to use the dedicated Administration(read) token for rulesets/immutable-release controls while reading ordinary repository metadata with the workflow GitHub token.
- Keep `delete_branch_on_merge=true` as a fail-closed release requirement without increasing Release job administration permissions or weakening main/tag governance.
- Release/governance infrastructure only: DSP behavior, acoustic policy, public API/ABI, research authority, HIL and Product Qualification semantics are unchanged.

# 2.3.53

- Make GitHub-native merged-branch cleanup authoritative by requiring repository `delete_branch_on_merge=true` in the live release-governance audit.
- Retire the redundant post-merge branch-GC workflow and dedicated implementation after repeated main-push evidence showed merged heads were already deleted by the platform; preserve exact historical blob SHAs and retirement evidence.
- Keep research/terminal stale-ref GC for nonstandard lifecycle branches. Main/tag rulesets, immutable-release enforcement, DSP behavior, public API/ABI, HIL and Product Qualification authority are unchanged.
- Decouple PCR02 DSP counterfactual contracts from terminal-branch GC governance, and allow only a SemVer-only `CMakeLists.txt` diff through the PCR02 measurement-only boundary; all other product build-surface changes remain rejected.
- Make PCR02 real-AEC confirmation impact semantic: parent workflow edits trigger the expensive real-corpus gate only when the `aec-tail` or reusable-confirmation job block actually changes; contract/trigger-only maintenance no longer causes a contradictory mixed-scope confirmation run.

# 2.3.52

- Extend reproducible validation-artifact compaction with an explicit deterministic-generator mode that binds exact repository revision, generator/model SHA-256, seed, duration, corpus hash and per-file source-manifest hashes before removing generated payloads.
- Compact the twice-weekly three-seed AEC motion regression artifacts only after validation completes. The regression remains development-only with candidate/confirmation budgets fixed at zero and promotion disabled; synthetic PCM/ground-truth payloads are omitted from uploads because the generator is deterministic and self-tested.
- Existing Hosted Real Audio/AEC external-source compaction remains backward-compatible. DSP behavior, validation thresholds, shipping defaults, HIL and Product Qualification authority are unchanged.

# 2.3.51

- Compact daily Hosted Real AEC and Microsoft P.808 validation artifacts only after validation completes. Exact external source revision/path/hash identities, corpus/source manifests, validation report/evidence, builder hash, dataset-lock hash and rebuild provenance remain retained, while reproducible materialized audio copies are omitted from the uploaded artifact.
- Centralize hosted artifact compaction in a fail-closed self-tested helper and bind each artifact policy to the actual checked-out repository revision. Measured PR artifacts drop from about 15.1 MB to 10 KB for Hosted Real AEC and from about 1.16 MB to 10 KB for Hosted Real Audio.
- Validation inputs, acoustic policies and gates, 30-day retention, DSP behavior, public API/ABI, shipping defaults, HIL and Product Qualification authority are unchanged.

# 2.3.50

- Restore the release governance preflight to the dedicated `REPOSITORY_GOVERNANCE_TOKEN` with repository `Administration(read)`, which GitHub requires to read the current immutable-releases setting.
- Distinguish immutable-release governance states fail-closed: HTTP 404 means disabled, while HTTP 401/403 means the current credential cannot verify the setting. Main/tag ruleset requirements and immutable-release enforcement requirements are unchanged.
- This is release-governance infrastructure only; DSP behavior, acoustic parameters, public API/ABI, research authority, HIL and Product Qualification semantics are unchanged.

# 2.3.49

- Add fail-closed reuse of canonical baseline validation reports in bounded tuning. Reuse is opt-in and requires the full development/validation/shadow triplet.
- Bind canonical validation reports to the exact processor binary SHA. Before reuse, the tuning engine also queries the offline processor's machine-readable default tuning and requires it to match the search-space baseline exactly, then revalidates source revision, corpus, policy, dataset lock and processor bindings for every reused report.
- Validation smoke reuses the already-enforced 1307/2307/3307 baseline reports instead of rerunning the same baseline three more times. Candidate/holdout search semantics, scores, case-delta gates, promotion authority, DSP behavior, API/ABI, HIL and Product Qualification semantics are unchanged.

# 2.3.48

- Add bounded parallel execution for independent tuning holdout reports. The canonical tuning engine keeps `holdout_jobs=1` by default; callers may opt into 1..4 workers, and `executor.map` preserves the fixed validation-baseline / validation-candidate / shadow-baseline / shadow-candidate evidence order.
- Keep development-candidate parallelism and holdout parallelism independently bounded and fail closed on invalid worker counts. `validation-smoke` opts into two holdout workers while retaining the same processor, corpora, policy, dataset lock, search space, scoring, case-delta gates, validation/shadow regression gates and candidate decision semantics.
- This is an execution-scheduling/performance revision only. DSP behavior, acoustic thresholds, candidate ranking, promotion authority, API/ABI, HIL and Product Qualification semantics are unchanged.

# 2.3.47

- Replace canonical validation engine monkey-patching with an explicit immutable `EvaluationSemantics` profile. Processor invocation and render-correlation search are passed to case evaluation directly instead of mutating `run_validation_engine.invoke` / `max_abs_corr` at import time.
- Convert `render_corr_exact` and `stage_profile_support` from installers into pure builders, add an explicit upper-level `ValidationSemantics` for case/policy adapters, and migrate stage diagnostics, source-candidate evaluation, and Audio Quality extensions to consume those adapters without mutating engine globals. Canonical validation still uses the exact all-integer-lag correlation helper and the same stage-isolated capture behavior.
- Add deterministic assertions that building/running the canonical evaluator profile leaves engine function identities unchanged. Metric formulas, thresholds, corpus authority, DSP behavior and promotion authority are unchanged.

# 2.3.46

- Replace tuning/research optimizer monkey-patching with an explicit immutable `IterationSemantics` profile. Canonical tuning, dataset-aware research, case-scoped research and hierarchical algorithm+tuning paths now pass validator/scoring/regression/case-gate semantics directly instead of mutating imported module functions.
- Remove import-order/global-state coupling from `tuning_iteration.py`, the AEC-motion tuning and independent-replay wrappers, `research_optimizer_v3.py`, `research_optimizer_v5.py` and `research_joint_optimizer.py`. AEC-motion correlation metrics and dataset/case research extensions are explicit profile inputs; canonical tuning/replay continue to reject research-only scope fields.
- Add deterministic assertions that constructing/running v3/v5 profiles leaves engine validators, case gates and core rankers unchanged. Candidate generation, ranking math, regression thresholds, DSP defaults and promotion authority are unchanged.

# 2.3.45

- Fail closed on unknown `objective` keys and unknown nested keys in `objective.metrics[]` / `objective.case_delta_gates[]`, and require each metric's schema-required base fields. Misspellings such as `minimum_improvements_score`, `dataset` for `datasets`, or `case_id` for `case_ids` can no longer be silently ignored or replaced by execution defaults while the report still describes the intended search.
- Make the published search-space schema match the real research contract by defining `datasets`, `minimum_units` and `case_ids`, with non-empty unique string IDs and bounded integer coverage. The canonical CALL tuner explicitly rejects those research-only scoping fields instead of pretending to honor them.
- Centralize dataset/minimum-unit/case-id structural parsing in the canonical tuning engine; research v3/v5 validators now opt into their supported scopes explicitly and reuse the shared parser. Deterministic negative tests cover unknown nested keys and invalid scoped-ID types. Candidate ranking, DSP defaults and promotion authority are unchanged.

# 2.3.44

- Add a fail-closed `paired` tuning strategy for correlated controls that must move together. Parameter lists are zipped by index, must have equal lengths, and each complete tuple is validated with the canonical tuning contract before candidate generation; illegal AGC/limiter pairs therefore fail before execution.
- Make adjacent-sensitivity evidence strategy-aware: paired searches report the already-evaluated previous/next tuple on the paired path instead of inventing one-axis neighbors that the search never ran. Deterministic self-tests cover valid generation, unequal-length rejection, illegal coupled tuples, and paired-neighbor evidence.
- Add `call-agc-limiter-frontier-v1.json`, a bounded non-shipping research search anchored at the measured `aec_mu=0.24`, `ns_floor=0.07`, `agc_target_dbfs=-16`, `limiter_dbfs=-14` frontier point and stepping legal AGC/limiter pairs down to `-22/-20` dBFS. This directly measures the lower coupled frontier that v2.3.43 documentation left explicitly unmeasured; promotion authority is unchanged.

# 2.3.43

- Fail closed on unknown or missing top-level search-space keys instead of defaulting them. `validate_search_space` read every optional key with a default and rejected no unknown key, so `strategies` in place of `strategy` silently ran a space as one-at-a-time while the report still described it as cartesian, and a misspelled `max_candidates` was silently replaced by the cap default. Both changed the search that was actually run without changing what the report said it was.
- Require the top-level keys that the published `search-space.schema.json` already requires (`schema_version`, `search_space_id`, `strategy`, `max_candidates`, `baseline`, `parameters`, `objective`) and remove the now-unreachable defaults in `generate_candidates`. Measured blast radius: all 14 search-space-shaped JSON files in the repository already satisfy the stricter contract, so no committed space changes behaviour.
- Extend the deterministic self-test with a space carrying misspelled keys and a space missing `strategy`, both of which must fail closed.

# 2.3.42

- Make adjacent-search evidence coverage explicit without executing any extra tuning candidate. The sensitivity report now records total one-step neighbor slots, evaluated and unobserved counts, complete/incomplete coverage, and each unobserved slot with reason `not_evaluated_in_development_search`.
- Preserve `neighbor_count` as the evaluated-neighbor count for compatibility and add `evaluated_neighbor_count` explicitly. This prevents one-at-a-time searches from making a partially observed local neighborhood look complete when a theoretical one-step combination was never generated by the bounded search.
- Extend deterministic self-tests across complete Cartesian coverage and incomplete one-at-a-time coverage. Candidate generation, score-first gate-compliant selection, DSP runtime defaults, shipping baseline and HIL/Product Certification authority are unchanged.

# 2.3.41

- Add deterministic adjacent-search sensitivity evidence for the development-selected tuning. The engine now reports already-generated candidates one grid step away along exactly one configured search axis, including their score, case-delta gate summaries/violations and compliant/violating counts.
- Never synthesize or execute missing Cartesian combinations for sensitivity analysis: a neighbor is reported only when that exact tuning was already part of the bounded development search. Candidate generation, score-first gate-compliant selection, validation/shadow replay and promotion authority remain unchanged.
- Extend self-tests with a Cartesian grid where one immediate neighbor is compliant and the other violates a case gate, proving the evidence exposes a fragile local boundary without changing the selected candidate.

# 2.3.40

- Make per-case tuning robustness explicit in iteration evidence without changing candidate-selection behavior. Every case-delta gate summary now records margin to its configured lower and/or upper bound plus the binding bound and binding margin; positive margin is remaining headroom and negative margin is a violated bound.
- Repeat the selected candidate's development case-delta summary directly in the result and declare the active policy as highest development score among case-gate-compliant candidates. Margin remains evidence only and does not silently become a ranking objective.
- Extend tuning self-tests across lower-bound headroom, upper-bound headroom and negative violation margins. Search spaces, DSP runtime defaults, shipping baseline, HIL/Product Certification authority and product behavior are unchanged.

# 2.3.39

- Fail closed when an objective metric declared by a tuning search space is absent from the baseline summary. Such a term was previously skipped silently, which removed its weight from the score and disabled its regression gate at the same time, with no report entry and no error. A corpus that does not produce a declared metric is now a hard configuration error instead of a silent scoring change.
- Keep the candidate-side behaviour unchanged: a metric that the baseline produces but the candidate does not is still reported as an explicit `objective_metric_missing` penalty by `tuning_iteration.py`, so the strict guard layer keeps working as designed.
- Extend the tuning self-test with a baseline summary that omits a declared objective metric and assert that both scoring and regression evaluation fail closed on it. Metric names, thresholds, search spaces, product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.38

- Add paired per-case regression gates to the two CALL tuning search spaces (`call-v1`, `call-pr-smoke-v1`), which previously carried none. Aggregate objectives rank candidates by population statistics whose tail index is chosen by absolute metric value, so a control that only moves a subset of scenarios can leave every aggregate term unchanged while individual cases regress. On the PR-smoke corpus the selected `aec_mu=0.24` development candidate carries a -0.2895 dB worst-case near-end SI-SDR improvement delta and a -0.4175 dB worst-case noise attenuation delta that no aggregate term observes; six of its seven weighted objective terms are exactly zero.
- Extend the tuning iteration engine so a gate applies to the subset of cases that define its metric, because metrics are intrinsically per-scenario (near-end SI-SDR covers 15 of 27 smoke cases, noise attenuation 12, ERLE 11). Coverage that differs between baseline and candidate remains a hard `case_metric_coverage_mismatch` violation, and a gate matching no case fails closed as `case_gate_not_applicable`. Add `minimum_delta`/`maximum_delta` bounds, the `max` per-case delta statistic for minimize-direction metrics such as VAD false positive rate and output clip fraction, and `min_cases` so a gate cannot pass vacuously. Extend the tuning self-test to cover partial applicability, upper bounds and fail-closed gate configuration.
- Declare `objective.case_delta_gates` in the tuning search-space schema, which previously omitted the field already used by the AEC-motion and NS stage spaces.
- Extend the `call-v1` grid past its truncated edges: `ns_floor` down to 0.05 and `agc_target_dbfs` up to -16.0, with `max_candidates` raised to 32. The wide search had been selecting its winner at the very edge of both grids, and a directed probe showed `ns_floor` has an interior peak at 0.07 that the old grid started to the right of.
- Add `search-spaces/call-interaction-v1.json`, a bounded Cartesian research run over `ns_floor` x `agc_target_dbfs`. One-at-a-time cannot express combinations, and these two controls stack: the best single-control change scores 1.5458 while the best gated combination reaches 3.0721. It also shows the gates binding at the right place, rejecting the highest-scoring grid point (3.1266) on a -0.7703 dB worst-case noise attenuation delta and selecting the best compliant point instead. `aec_mu` is deliberately excluded and the reason is recorded in `validation/tuning/README.md`: every probed combination raising it above the baseline violates the near-end SI-SDR gate, because the per-control costs of roughly 0.27 dB each are individually inside the 0.75 dB tolerance but exceed it when stacked.
- Keep the aggregate objective, scores, decision authority and product DSP unchanged: under the PR-smoke space the selected development candidate, its identifier and its score are bit-identical before and after this change. The gates reject candidates the aggregate objective had scored as acceptable or merely weak (`ns_floor=0.14` at +0.0358, `0.16` at +0.0842 and `0.18` at +0.6332, with worst-case noise attenuation deltas of -0.8119, -1.5905 and -2.3299 dB; `aec_mu=0.20` with a VAD false positive rate excursion of +0.0615).
- Record the held-out behaviour of the selected interaction candidate from the replay artifacts the engine already persists: `ns_floor=0.06` with `agc_target_dbfs=-15.0` scores 3.0721 on development and, recomputed with the same engine, +6.2844 on validation and +3.3241 on shadow, with zero gate violations on either partition. Its worst-case per-case deltas stay inside the 0.75 dB tolerance on both held-out partitions but only just (near-end SI-SDR -0.5892 and -0.6079 dB, noise-only attenuation -0.7167 and -0.6974 dB), so this remains a discovery signal: promotion still requires the blind holdout, resource, HIL and product certification workflow.
- Document two findings from probing past the edge of the interaction grid: `agc_target_dbfs` stops at -15.0 because that is where the paired gates bind, not because the grid is truncated (-14.0 and -13.0 score higher at 3.1618 and 3.1757 but violate noise attenuation at -0.9851 and -1.2595 dB), and the selected candidate rides only 0.013 dB inside that gate while stepping back to -16.0 gives up about 5% of the score for roughly eighteen times the margin and better near-end SI-SDR on all three partitions. The engine keeps selecting by score; selecting by margin is a policy decision and is not changed here. The development ranking is also not a reliable ordering at this granularity: `ns_floor=0.07` with `agc_target_dbfs=-16.0` scores 2.9663 on development against 2.9143 for `ns_floor=0.06`, yet only +5.5518 and +2.7915 on the held-out partitions against +6.1094 and +3.1605, so differences of a few hundredths of a development score must not be read as ordering evidence.

# 2.3.37

- Reuse the four highest coarse SYNC correlation peaks when applying the uniqueness gate instead of rescoring the full delay range after local refinement. The coarse grid spacing and uniqueness guard mean at most three coarse candidates can be excluded around the refined peak, so the fourth retained peak is sufficient to recover the exact runner-up outside the guard.
- Preserve the existing delay score, correlation threshold, peak-ratio threshold, route-jump confirmation, drift compensation and public API/ABI semantics; this is a bounded CPU optimization only.
- The original exact-head experiment passed Hosted Real Audio Validation, Hosted Real AEC Validation, DSP Stage Validation and Audio Quality Evaluation; its Verify failure was solely the missing SemVer increment. This version reapplies the same optimization on current main for fresh full validation.

# 2.3.36

- Reuse the canonical bounded alignment search directly for quality interference projection metrics instead of calling aligned SI-SDR only to discard its score. Each interference case now avoids two unnecessary full SI-SDR span evaluations while preserving the exact canonical alignment result.
- Add fail-closed self-test coverage that the interference path uses alignment-only evaluation and does not regress to computing discarded SI-SDR values.
- Quality metric definitions, thresholds, report schema, product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.35

- Replace repeated full rescans of overlapping 100 ms quality ERLE windows with a constant-memory rolling energy accumulator. Each 10 ms step now updates only the leaving and entering samples while preserving the existing window positions and exact legacy ERLE curve values for S16 PCM.
- Keep quality metric definitions, convergence/recovery semantics, thresholds, report schema, product DSP, public API/ABI, shipping defaults and Product Qualification authority unchanged.

# 2.3.34

- Reuse canonical runtime context across quality extensions so clean/echo references, VAD labels and mono input views are not reloaded or rebuilt after the single processor invocation.
- Reuse the canonical clean-to-output alignment already recorded in `output_alignment_samples` for near projection gain instead of running the bounded alignment search a second time.
- Add fail-closed quality self-tests that reject duplicate reference reads, duplicate label reads and duplicate clean alignment while preserving one processor invocation per case. Reports, metric formulas, thresholds, product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.33

- Remove quality-metric alignment copies from near-end projection gain and AEC convergence/recovery evaluation. Canonical quality metrics now use start/count spans over existing PCM buffers instead of materializing aligned signal lists.
- Remove per-window PCM slice allocations from quality ERLE curves while preserving the same 100 ms window, 10 ms step, sample traversal order and formula. The legacy `_align()` materializing helper remains as a compatibility wrapper.
- Add deterministic equivalence coverage against the previous allocating projection and window-ERLE computations. Product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.32

- Eliminate the second processor execution for quality opt-in validation cases. Canonical metrics are now computed from an already-invoked runtime result, and quality extensions reuse the same output/trace/input buffers.
- Preserve the existing `evaluate_case()` behavior for ordinary callers while adding an internal runtime-evaluation helper for reuse. A self-test fails closed if a quality case re-enters the base evaluator and asserts exactly one processor invocation.
- Update quality-metric documentation to reflect single-invoke semantics. Metric formulas, thresholds, report fields, product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.31

- Read raw S16LE PCM directly into compact `array('h')` storage with `array.fromfile()`, avoiding the transient full-file bytes buffer previously created before every canonical raw decode.
- Add a sample-only audio reader so clean/echo/interference/noise reference paths do not retain unused raw bytes for non-WAV inputs. WAV decode-and-stage and compatibility `read_audio()` / `read_audio_array()` behavior remain unchanged.
- Add deterministic coverage binding direct-file and sample-only reads to the existing compatibility decoder. Metric math, thresholds, report fields, product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.30

- Keep canonical validation PCM on compact `array('h')` storage through decode, processor output, stage-profile replay and quality-reference reads instead of materializing a second Python list copy for every signal.
- Preserve `read_raw()` and `read_audio()` as compatibility list-returning APIs while the canonical hot path uses new array-backed readers. Existing raw/WAV validation, mono semantics, metrics, thresholds and report fields are unchanged.
- Add deterministic coverage binding compact-array decoding to the existing list compatibility decoder. Product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.29

- Stop materializing identical temporary copies for raw PCM inputs in canonical validation. Existing non-WAV S16LE mic/render files are now passed directly to the processor while still being decoded for metrics; WAV inputs retain decode-and-stage behavior because the processor requires raw PCM.
- Add deterministic staging self-tests proving raw PCM reuses the original path without creating a copy while WAV input still produces byte-identical staged PCM. Metric math, thresholds, report fields, product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.28

- Eliminate redundant raw-PCM ingestion work in canonical validation: non-WAV inputs are now read once and decoded from the same in-memory bytes instead of reading the file a second time through `read_raw()`.
- Avoid copying already-mono microphone PCM in canonical validation and quality-metric replay. Multi-channel extraction retains the existing materialized channel behavior; the legacy `mono()` helper remains unchanged.
- Add deterministic self-tests for in-memory S16LE decoding and mono zero-copy semantics. Metric math, thresholds, report fields, product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.27

- Fuse clean-input exact-reference detection into the first canonical SI-SDR span pass. Near-end input cases now derive SI-SDR and exact-identity applicability in the same two PCM scans instead of running a third full identity scan.
- Preserve SI-SDR math, alignment, exact-identity semantics (including identical silence), aggregate applicability, thresholds and report fields. Self-tests bind fused results to the existing standalone identity path for identical, non-identical and zero-energy inputs.
- Product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.26

- Remove tail-half PCM slice materialization from canonical ERLE evaluation. The evaluator now accumulates echo/output energy directly over the existing second-half span, reducing transient allocation and memory bandwidth for long AEC validation cases.
- Preserve the ERLE window, sample order, formula and thresholds; add deterministic equivalence coverage against the previous slice-based implementation. Product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.25

- Remove the remaining PCM slice materialization from canonical near-end alignment. The evaluator now carries aligned reference/estimate start offsets plus sample count through SI-SDR and exact-reference applicability, so clean-input and output near-end metrics no longer need temporary aligned signal copies.
- Retain the existing materializing `aligned_pair()` helper as a compatibility wrapper while canonical metric execution uses the allocation-free span path. Self-tests bind span offsets/count, legacy pair contents, SI-SDR and exact-identity results to the same alignment semantics.
- Alignment search, SI-SDR formula, aggregate applicability, thresholds, report fields, product DSP, public API/ABI and Product Qualification authority are unchanged.

# 2.3.24

- Remove full-signal slice and float-list materialization from canonical SI-SDR evaluation. The evaluator now accumulates reference energy/cross energy and target/residual energy directly over the existing aligned sequences, reducing transient memory and allocation pressure for long validation corpora.
- Preserve SI-SDR formula and sample traversal order; add a deterministic self-test that compares the allocation-free implementation against the previous allocating implementation to sub-picodB tolerance. Alignment windows, metric applicability, thresholds, report fields, product DSP, public API/ABI and Product Qualification authority are unchanged.

# 2.3.23

- Reuse the canonical bounded clean-input alignment for both input near-end SI-SDR and exact-reference applicability. Clean-reference cases now perform one input alignment search instead of recomputing the same search for the identity check; output alignment remains unchanged.
- Keep metric math, lag search bounds, report fields, aggregate applicability, acoustic thresholds, product DSP, public API/ABI and Product Qualification authority unchanged. Add self-test coverage that the reusable aligned-pair helpers produce the same SI-SDR/alignment result as the existing wrapper.

# 2.3.22

- Fix near-end SI-SDR improvement aggregates being dominated by cases whose metric-aligned microphone PCM is exactly the clean near-end reference. Those inputs have no artifact to remove; their very large finite input SI-SDR comes only from the evaluator numerical floor, so subtracting it turns pipeline insertion into a meaningless roughly -230 dB "improvement".
- Define applicability from signal identity instead of a dB heuristic: the evaluator reuses its bounded sample-exact alignment and excludes a case from near-SI-SDR improvement aggregates/distributions only when the aligned input and clean reference are sample-for-sample identical. High-quality but non-identical inputs remain eligible regardless of SI-SDR value.
- Apply the same eligibility to median, p10 and scenario distributions, report the applicable-case count, and keep each raw per-case improvement value plus the absolute `near_si_sdr_db` and every existing per-case gate. An aggregate with no applicable cases remains fail-closed through the existing missing-metric rule.
- Reports before and after this release are not directly comparable on near-SI-SDR improvement aggregates when exact-clean inputs are present, and policies gating those aggregates may change verdict accordingly. Dataset locks, other metric definitions, product DSP, public API/ABI, shipping defaults and Product Qualification authority are unchanged.

# 2.3.21

- Fix Linux runtime tuning admission going stale when the caller changes tuning directly on a pipeline it owns before start or after stop. While stopped, the producer projection is rebuilt from the pipeline's current AGC pair and all still-pending tuning commands are replayed in FIFO order, so validation matches the state the worker can actually reach.
- Fail closed when a caller-owned direct change makes an already accepted pending tuning sequence pair-invalid: further tuning admission and `ap_runtime_start()` return `AP_ESTATE` until the live pipeline is repaired. While running, the runtime never re-reads worker-owned pipeline state and continues from the producer projection only.
- Add deterministic coverage for direct tuning after open, caller changes to fields not owned by pending commands, invalidated pending sequences, repair/restart, and start-time hand-off. Document the stopped/running ownership boundary in `docs/API_CONTRACT.md`.
- Public struct layouts, Linux runtime private state size, realtime DSP behavior, acoustic thresholds, research authority and product tuning ranges are unchanged.

# 2.3.20

- Hard-cut real-target route configuration to one reviewed board-manifest authority across laboratory control, Trusted Runner Readiness, HIL and Product Certification. Remove the HIL/labctl compatibility route assertions and Product Certification's parallel capture/playback/far-end/sample-rate/microphone/DSP-CPU/power inputs; physical route and power settings are now derived from the board manifest.
- Centralize board validation in `tools/hil_board.py`, including placeholder/newline rejection, route bounds, finite positive power scale, far-end fixture readiness and live power-sensor readability. Readiness/HIL/Certification reuse this contract instead of carrying separate board validation rules.
- Bind Product Certification evidence to the exact board bytes: collector v3.2 derives `audio_route` from the canonical board parser, materializes `evidence/board-manifest.json`, records `board_manifest_sha256`, and the v4 validator verifies that hash when present without invalidating historical v4 records. `release_tag` is now explicit rather than carrying a stale default.
- Disable ordinary Dependabot version-update PRs for `/lab` because laboratory dependency changes are release-bearing and must land with SemVer + CHANGELOG + full verification; security updates remain a separate reviewed/versioned path.
- Correct the `ap_pipeline_get_config()` contract to state that it returns the current effective configuration, including accepted runtime tuning fields, and add read-back coverage. Realtime DSP algorithms, acoustic thresholds, public struct layouts and Product Qualification results are otherwise unchanged.

# 2.3.19

- Update the exact-pinned laboratory provisioning dependency from `ansible-core==2.19.12` to `ansible-core==2.19.13`; lab/provisioning changes remain release-bearing and do not bypass the repository SemVer gate.
- Remove duplicate lab dependency version literals from the documentation consistency checker: each `lab/requirements-*.txt` file remains its version authority, while CI still requires the expected package to be one exact `name==X.Y.Z` SemVer pin.
- Realtime DSP, public API/ABI, acoustic thresholds, shipping defaults, HIL readiness and Product Qualification authority are unchanged.

# 2.3.18

- Fix Linux runtime tuning admission so target-only and limiter-only AGC updates are validated against the full tuning pair that will exist when the DSP worker applies them, not just against each field's standalone numeric range.
- Track a single-control-producer projected AGC target/limiter pair through already accepted queued tuning commands. This makes a later command validate against prior pending commands in FIFO order while preserving DSP-worker ownership of the live pipeline; invalid or full-queue submissions do not advance the projection.
- Add regression coverage for individually valid-but-pair-invalid partial updates and for a pending target update that changes the validity of the next limiter command. The Linux runtime private state grows by 8 bytes (two projected floats); public struct layouts, realtime DSP behavior, acoustic thresholds, research authority and product tuning ranges are unchanged.

# 2.3.17

- Single-source the control-plane range checks in `src/ap_limits.h` (`ap_tuning_aec_mu_ok`, `ap_tuning_ns_floor_ok`, `ap_tuning_agc_target_ok`, `ap_tuning_limiter_ok`, `ap_tuning_agc_pair_ok`) so `ap_pipeline_validate_config()`, `ap_pipeline_apply_tuning()` and the Linux runtime command validator reject identical inputs instead of carrying three separate copies of the literals.
- Reject beamformer geometry the lag search cannot represent instead of clamping it: `mic_spacing_mm` is now limited to the spacing whose acoustic TDOA still fits `AP_BF_HISTORY` samples (171.5 mm at a 16 kHz internal rate, 343 mm at 8 kHz) and returns `AP_EINVAL` beyond it. The acceptance test reuses the beamformer's own lag-span expression, so the validator and the clamp cannot disagree by a rounding step.
- Add `ap_pipeline_get_config()` and `ap_pipeline_get_tuning()` so callers can read back the configuration and tuning the control plane actually accepted. `ap_pipeline_get_tuning()` returns a mask carrying all four `AP_TUNING_*` bits with `reserved[]` zeroed, so the result can be fed straight back into `ap_pipeline_apply_tuning()`.
- Repair the `audio_pipeline_runtime` target's private include path so the Linux runtime resolves the internal limits header.
- Preserve the public ABI: the new entry points are additive only and no `ap_config_t`, `ap_tuning_t` or `ap_metrics_t` layout changes. Realtime DSP behaviour, acoustic thresholds, resource baselines, HIL and Product Certification authority remain unchanged.

# 2.3.16

- Add research-only DSP/data coverage infrastructure for LOCATA, MIMII and MIMII-DUE plus a hash-bound PCR02 dual-microphone self-noise capture contract; commercial-core/commercial-plus, Trusted Runner readiness, HIL and Product Certification authority remain unchanged.
- Expand Microsoft AEC Challenge research coverage to eight real Git-LFS materialized cases spanning far-end static/movement and double-talk static/movement. Evaluate far-end echo suppression and double-talk robustness under separate research policies so heterogeneous scenario semantics cannot approve or reject each other through one corpus-wide aggregate.
- Preserve acoustic thresholds and realtime DSP unchanged. Large-route correlation ambiguity remains diagnostic-only, research failures remain visible, and public/research data cannot promote shipping defaults or substitute for SSC305/HIL/Product Certification evidence.

# 2.3.15

- Add additive scenario-aware validation summaries so each acoustic scenario reports only the quality metrics actually materialized for its cases, with count/min/p10/median/max distributions instead of forcing engineers to interpret heterogeneous corpus-wide aggregates alone.
- Preserve every existing corpus-wide summary field and every case/aggregate acoustic gate unchanged; `scenario_metrics` is diagnostic evidence only and cannot approve or reject a candidate. Self-tests require metric applicability to remain isolated between speech and echo scenarios.
- This maintenance release changes validation evidence/reporting only. Realtime DSP, public API/ABI, algorithm defaults, acoustic thresholds, dataset authority, HIL and Product Qualification authority are unchanged.

# 2.3.14

- Repair Nightly historical-trend handling for zero-MAD baselines: an undefined robust z-score is retained as explicit `zero_mad` diagnostic evidence instead of being represented as infinite statistical significance.
- Preserve the existing fail-closed thresholds unchanged: bad-direction deltas above 15% still fail through the percentage gate, and finite robust z-scores above 4.0 still fail independently when historical dispersion exists. Zero-MAD deltas below the percentage limit may enter the success-only history so the baseline can converge instead of deadlocking permanently.
- Emit strict JSON trend evidence (`allow_nan=False`) with explicit robust-z availability state, triggers and diagnostics. This maintenance release changes historical measurement/evidence behavior only; realtime DSP, public API/ABI, acoustic thresholds, shipping defaults and Product Qualification authority are unchanged.

# 2.3.13

- Repair the I008 resampler performance comparator so base and head are both configured with the explicit FAST backend, preventing the project default BANDLIMITED backend from being compared against FAST and producing a false 72%–90% improvement artifact.
- Fail the paired comparator closed unless every `AP_*` CMake cache entry is behavior-equivalent between base and head, excluding only `AP_BUILD_SOURCE_REVISION`; retain the existing seven-repetition/100000-frame, eight-path regression gate and its conjunctive >10% plus >0.05 us threshold.
- This maintenance release changes performance-measurement infrastructure only: realtime DSP, public API/ABI, algorithm defaults, acoustic gates and Product Qualification authority are unchanged. The previously exposed I008 comparator evidence remains engineering lineage, not independent acoustic confirmation.

# 2.3.12

- Replace the legacy five-tone/moving-earliest-path AEC motion development generator with the I001-audited rigid 0.08 m speaker/microphone geometry: fixed 42 ms direct path, 40 ms nominal reference, first-order wall-image reflections, deterministic colored/speech-envelope broadband excitation, and model-hash-bound per-frame ground truth.
- Add I002 measurement-migration qualification with deterministic known-answer and negative controls, fail-closed stale-output/scope checks, and one canonical bundle path. Shipping DSP, public API/ABI, defaults, canonical evaluator/policy, dataset locks and resource baselines are unchanged.
- Keep authority boundaries explicit: generated motion and repeatedly observed Hosted Real Audio/AEC data are regression evidence, not fresh independent promotion data; real product capture, DUT/HIL, Extended Real and Product Certification remain outside the current software/public-data phase and are not inferred from hosted PASS results.

# 2.3.11

- Add health-selected failover for one-sided low-frequency microphone contamination while preserving the existing severe-mismatch 75/25 fail-soft path for ordinary sensitivity/SNR degradation. Hard bypass is admitted only after two consecutive low-ratio/low-roughness tracking updates require an actual channel-selection flip, and exits through bounded eight-update recovery hysteresis.
- Bind the BF hard-fault change to exact-source HPF→BF regression and frozen differential confirmation. On unseen seeds 13307/14307/15307, all six wind cases match the frontend-equivalent healthy single-microphone oracle while improving about +17.79..+17.89 dB over exact base `b68b862f98d8b3aa1ba77e384a5dd60d955c1f23`; every non-wind control/fault/soft-sensitivity output remains byte-exact to that base.
- Preserve the public v2 API/ABI and the established BF sensitivity envelope; BF hard-fault development/confirmation, BF Sensitivity, AGC/BF Stage, DSP Stage, Hosted Real Audio and Hosted Real AEC gates all remain required evidence. Deterministic hosted evidence does not replace Extended Real, real DUT/HIL or formal Product Certification.

# 2.3.10

- Ship the independently confirmed VAD strong/weak hangover refresh policy: probability >=0.50 refreshes the historical 8-frame hold, while marginal admissions above the unchanged local/NS decision thresholds extend only to max(current, 6) and never truncate stronger continuity.
- Bind promotion to independent fixed-hypothesis evidence: unseen synthetic seeds 4307/5307/6307 plus a separately selected and hash-pinned AMI ES2004a external-timing microset all pass the predeclared recall/F1/FPR regression contract with no candidate search on those authorities.
- Add an exact-source shipping conformance gate across seeds 1307/2307/3307/4307/5307/6307 requiring zero frame-level `vad_active` mismatch against the confirmed policy while retaining all existing VAD case gates; public v2 API/ABI, VAD state layout, probability generation, NS fusion and decision thresholds remain unchanged.

# 2.3.9

- Accelerate scalar residual-echo suppression release only after double-talk/near-end protection engages, using the bounded-selected 0.20 release alpha while preserving normal release, far-only targets/floors and suppression attack behavior.
- De-latch frequency-domain RES history during double talk with the same 0.20 release alpha; frequency RES remains disabled for the current double-talk output, and explicit far-only re-entry gates prevent the faster state release from creating a prolonged echo-leak window.
- Add deterministic three-seed Activity/DTD/RES hand-off and re-entry gates plus a bounded 0.15/0.20/0.25/0.30 selector; 0.15 fails the joint scalar/frequency contract and 0.20 is the minimum passing candidate. Public v2 API/ABI remains unchanged.

# 2.3.8

- Stabilize two-mic TDOA tracking with per-lag EWMA correlation scores while preserving the existing four-frame steady-state scan cadence and adding first-frame acquisition to remove the startup blind window.
- Add fail-soft weak-microphone reliability handling for severe sensitivity/SNR loss: freeze the accepted lag and use a bounded 75/25 strong/weak mix with coherent-gain normalization, while normal and pure channel-gain mismatch cases retain ordinary delay-and-sum behavior.
- Promote the three-seed BF sensitivity envelope to a product-candidate gate: global-gain 0.35x must retain at least +1.0 dB SI-SDR improvement, sensitivity-floor 0.55x at least +0.5 dB, and sensitivity-floor 0.35x must be non-degrading; public v2 API/ABI remains unchanged.

# 2.3.7

- Add stage-isolated canonical validation profiles for VAD, NS, AGC and two-mic beamforming, plus deterministic three-seed regression evidence so per-stage failures can be attributed before full-pipeline replay.
- Fix the VAD noise-floor one-way latch with bounded crest-factor-aware noise adaptation and transient suppression; deterministic stationary/impulsive hard negatives now enforce `max_vad_false_positive_rate <= 0.25` instead of merely reporting the metric.
- Add a bounded NS-only `ns_floor` tuning search that replays development candidates through independent validation/shadow partitions and can emit only a non-shipping acoustic candidate; public v2 API/ABI, shipping tuning authority and product-certification requirements remain unchanged.

# 2.3.6

- Replace the sparse render-correlation lag scan with phase-complete evaluation of every integer lag in the existing +/-100 ms window; a validation-only C11 helper selects the winning lag and the reported value is recomputed by canonical `normalized_corr(..., stride=4)`.
- Fail validation closed if the host helper cannot be compiled or if native/canonical scores drift, and bind the evaluator, loader, helper source/binary and compiler identity into validation evidence; no helper is installed or linked into the product SDK/runtime.
- Preserve `max_output_render_corr_ratio=1.20`, all acoustic policies/dataset locks, public API/ABI and realtime DSP behavior. Exact-search research run `33843998920` repaired known and fresh colored lag-grid false failures while retaining tonal/canonical/generic PASS results; one-way Hosted Real AEC qualification run `33850125730` passed 4/4 with positive aggregate render-correlation reduction.

# 2.3.5

- Add tail-aware continuous-motion AEC tuning with deterministic candidate parallelism, p10 render-correlation scoring, aligned per-case delta eligibility, and independent validation/shadow replay.
- Fail candidate selection closed on hard-case correlation/ERLE regressions; fixed high `aec_mu` values may improve aggregate ERLE while still being rejected from promotion.
- Harden aligned-case evidence against empty, duplicate, missing, or extra case identities, and preserve product DSP defaults, public API/ABI, real-data holdouts, and shipping authority unchanged.

# 2.3.4

- Add a deterministic continuous-motion AEC development corpus with multi-seed smooth delay/gain/multipath variation, explicitly limited to regression/development authority.
- Add a dedicated GitHub-hosted three-seed motion regression workflow using the canonical validation evaluator and sealed evidence artifacts.
- Preserve DSP defaults, public API/ABI, real-data holdouts and shipping authority unchanged; hosted real AEC remains a one-way promotion gate and is never used as tuning input.

# 2.3.3

- Add a GitHub-hosted, hash-pinned Microsoft AEC Challenge real microset with two static and two moving far-end single-talk cases.
- Enforce balanced static/movement coverage, overall render-correlation non-regression, and per-case far-end output RMS non-amplification.
- Seal source, processor, compiler, build-info, policy and report bindings as validation-grade evidence without replacing blind, target/HIL or certification authority.

# 2.3.2

- Preserve AEC movement tracking by limiting the sustained far-end adaptation throttle to stride 2 instead of forcing stride 4; explicitly configured stride 1 may still settle to stride 2.
- Prevent AGC from increasing gain during far-end-only activity while retaining attenuation and limiter behavior, so residual echo cannot be lifted toward the near-end speech target.
- Add backend-independent AEC steady-stride and AGC no-gain-up regression coverage without changing the public API or ABI.

# 2.3.1

- Add reproducible Ansible provisioning for the complete formal certification runner topology: `audio-validation`, `audio-target`, `audio-builder`, and `certification-archive` now share one versioned laboratory deployment model instead of leaving the shipping builder/archive roles as manual gaps.
- Fail `audio-builder` provisioning closed unless the operator supplies an existing absolute shipping compiler, sysroot and toolchain-root path and the unprivileged runner account can execute/read them; vendor shipping toolchains remain external and are never downloaded or invented by repository automation.
- Fail `certification-archive` provisioning closed unless the operator-installed absolute immutable lifecycle backend command exists and is executable; the reference inventory matches Product Certification's `/usr/local/bin/audio-pipeline-cert-archive` contract and never substitutes a fake/local archive implementation.
- Extend the required ordinary-user laboratory runtime gate to provision isolated builder/archive users, exercise both new roles twice for idempotence with test-only fixtures under `/tmp`, and preserve the no-sudo/no-system-path-write boundary.
- Preserve realtime DSP behavior, public v2 API/ABI, acoustic/resource/HIL thresholds, dataset locks/licenses and Product Certification authority; formal certification still independently re-runs exact builder/target/archive preflight and requires real DUT, lifecycle archive receipt, and shipping-policy 72 h evidence.

# 2.3.0

- Hard-cut repository acoustic evaluation to one canonical `validation/` framework; remove the obsolete parallel `eval/` runner/schema and migrate Quality/Nightly/required Audio Quality entrypoints to the canonical evaluator.
- Add machine-readable `validation/authority.json` as the executable evidence-authority source of truth. Canonical validation/tuning CLIs now enforce tier roles, sealed/dev/blind rules, bind authority SHA-256 into reports, and keep `product-certified` exclusively under certification schema v4.
- Add bounded dataset-driven tuning over the existing runtime-safe AEC/NS/AGC/limiter controls with deterministic development/validation/shadow partitions, baseline-relative multi-metric scoring, independent replay, hash-bound evidence and `ACOUSTIC_CANDIDATE` as the maximum hosted authority.
- Fail tuning closed when a candidate makes an existing objective metric disappear; reject duplicate/unknown objective metrics and prevent validation-grade/blind evidence from entering forbidden optimizer roles.
- Put bounded tuning inside the existing required `summary -> audio-quality -> validation-smoke` merge path, while leaving wider tuning search schedule/manual-only so PRs do not run the same optimizer twice.
- Add a required release-version invariant: release-bearing PRs must advance SemVer above the base revision and keep CMake/CHANGELOG versions identical, preventing `main` from diverging from an already-immutable release tag.
- Pin the CI Ubuntu base image by digest and extend Dependabot coverage to laboratory Python dependencies and the CI Docker base in addition to SHA-pinned GitHub Actions.
- Preserve the realtime DSP architecture, public v2 API/ABI, algorithm defaults, dataset locks/licenses, resource/acoustic/HIL thresholds and Product Certification authority unchanged; hosted tuning remains discovery/regression evidence only.

# 2.2.6

- Add a scheduled/manual real acquisition smoke for OpenSLR SLR31 `dev-clean-2` using the production `labctl.materialize_http` path: HTTPS acquisition, official MD5 validation, local SHA-256 acquisition seal, safe tar extraction, materialization marker and evidence upload.
- Re-run the same materialization to prove idempotency, then deliberately corrupt the cached archive and require the production materializer to reject it fail-closed.
- Keep this third-party network smoke outside the required PR merge gate so upstream mirror availability cannot block deterministic admission; no DSP/API/ABI behavior, dataset locks/licenses, acoustic/resource/HIL thresholds or Product Certification authority changes.

# 2.2.5

- Seal the permanent ordinary-user laboratory runtime admission gate into an immutable release: required full verification now executes real `audio-validation` and `audio-target` provisioning under fresh Ubuntu accounts with no sudo/admin membership.
- Preserve v2.2.3/v2.2.4 runner-local dataset, board-manifest, readiness and Product Certification defaults while versioning the current required-gate source state so `main`, tag and immutable Release no longer diverge.
- No DSP/API/ABI behavior, dataset hashes/licenses, acoustic/resource/HIL thresholds or Product Certification authority changed.

# 2.2.4

- Complete ordinary-user trusted-runner readiness defaults: blank public-validation cache/seal paths now resolve on `audio-validation` under `$HOME/audio-validation-data`, and blank target board manifests resolve through `AUDIO_PIPELINE_LAB_BOARD`, XDG config or `$HOME/.config/audio-pipeline/board.json`.
- Complete ordinary-user Product Certification target setup: blank `board_manifest` resolves only on the `audio-target` runner through the same runner-local board-path chain; explicit absolute system-mode paths remain supported.
- Extend permanent documentation/lab assurance contracts so `/opt`/`/etc` cannot silently return as readiness/certification defaults. No DSP/API/ABI, acoustic/resource/HIL thresholds, dataset hashes/licenses or certification authority changed.

# 2.2.3

- Make Extended Real automation leave the dataset root unresolved until the `audio-validation` runner executes; blank input resolves to `AUDIO_PIPELINE_LAB_DATA_ROOT` or `$HOME/audio-validation-extended`.
- Make HIL blank `board_manifest` resolve on the `audio-target` runner through `AUDIO_PIPELINE_LAB_BOARD`, XDG config, or `$HOME/.config/audio-pipeline/board.json` instead of a hard-coded `/etc` path.
- Make `labctl.py dispatch-validation` and `dispatch-hil` avoid leaking the operator machine's HOME paths into a different self-hosted runner unless an explicit path override is supplied.
- Preserve explicit system-mode `/opt`/`/etc` overrides and keep DSP/API/ABI, dataset hashes/licenses, acoustic thresholds, HIL thresholds and Product Certification authority unchanged.

# 2.2.2

- Fix `labctl.py self-test` so XDG and `AUDIO_PIPELINE_LAB_*` path overrides are treated as supported configuration instead of being rejected for living outside `Path.home()`.
- Refactor user-path resolution into a deterministic helper and self-test plain HOME defaults, XDG overrides and explicit laboratory-root overrides independently.
- Keep ordinary-user Ansible deployment, dataset acquisition semantics, validation authority, DSP/API/ABI and certification thresholds unchanged.

# 2.2.1

- Make ordinary unprivileged Ubuntu accounts the default laboratory deployment mode; no `/opt`, `/var`, `/etc`, service-account creation or sudo is required.
- Resolve runner, cache, state, validation data and board-manifest defaults under HOME/XDG paths while retaining explicit `lab_system_mode=true` for dedicated system installations.
- Install repository runners as `systemd --user` services in ordinary-user mode and document optional administrator-enabled linger only for reboot/no-login persistence.
- Let `labctl.py` default to HOME/XDG storage and fall back from `aria2c` to `curl` for resumable archive acquisition.
- Keep dataset hashes, readiness semantics, Extended Real authority and HIL/Product Certification boundaries unchanged.

# 2.2.0

- Productize the trusted laboratory as versioned `lab/` infrastructure for reproducible `audio-validation` and `audio-target` controller deployment.
- Pin the GitHub Actions runner distribution and validation/Ansible controller dependencies; registration tokens remain short-lived, runtime-only inputs.
- Add license-aware commercial-core materialization for exact-revision RealMAN val/test, official BUT ReverbDB RIR-only, MUSAN and Mini LibriSpeech, with acquisition seals and canonical per-file SHA-256 source manifests.
- Add reviewed operator-import paths for VOiCES/AMI/ICSI commercial-plus data instead of silently scraping terms-sensitive upstream layouts.
- Add a fail-closed `labctl.py` workflow for materialize/adopt/verify/readiness/Extended Real dispatch and SSC305 controller readiness/HIL dispatch.
- Gate the lab asset set, dataset/runner/dependency pins and `labctl` self-test through the existing required assurance consistency path.
- Keep lab readiness and public real-data validation below DUT HIL and formal 72 h Product Certification authority.

# 2.1.1

- Make post-release Extended Real automation reliable through the explicit `extended-real-post-release` repository-dispatch channel.
- Add a required hosted real-audio smoke using four exact-revision SHA-256-pinned CC-BY-4.0 Microsoft P.808 clips.
- Verify upstream SHA-256/Git blob identity, WAV geometry, stereo-to-mono materialization, 48 kHz boundary resampling, processor safety and hash-bound evidence on every PR/main Verify.
- Hosted real smoke remains validation evidence only; Extended Real, DUT HIL and 72 h Product Certification remain separate higher-trust gates.

# 2.1.0

- Add a separate extended-real validation family without changing the established Compact100/Full160 public-validation baselines.
- Add a license-aware extended dataset catalog with commercial, conditional, research-only, and catalog-only usage classes; research/NC/share-alike data cannot satisfy commercial or shipping evidence gates.
- Hash-bind every selected real audio input through normalized source manifests and verify those SHA-256 bindings again before corpus construction.
- Add real far-field/moving-source RealMAN cases, measured-room BUT ReverbDB + Mini LibriSpeech + MUSAN NS/BF cases, environmental hard-negative cases, and optional VOiCES/AMI/ICSI meeting/far-field stress suites.
- Add research-only AISHELL-4, permissive-filtered FSD50K and WHAM stress paths while keeping CC-BY-ND ACE catalog-only and non-transforming.
- Extend validation metrics with clipping, DC offset, output level drift, VAD precision/recall/FPR/FNR, speech-active attenuation, tail percentiles, scenario pass rates and dimension-coverage gates.
- Stratify blind HMAC holdouts by scenario or dataset so required acoustic families cannot disappear from the hidden partition by chance.
- Automate exact-SHA Extended Real commercial-core validation on published releases and commercial-plus weekly through one canonical workflow; automation remains fail-visible until `EXTENDED_REAL_ENABLED=true`.
- Keep extended-real validation non-authoritative for product shipping: real DUT HIL, product acoustic/thermal/power evidence and 72 h certification remain separate mandatory gates.

# 2.0.1

- Require immutable 40-character commit SHA inputs for manual trusted-runner readiness, public validation, HIL, and formal Product Certification evidence entrypoints.
- Bind public Compact/Full validation reports explicitly to the resolved checkout SHA instead of relying on the workflow-dispatch `GITHUB_SHA`.
- Bind every trusted-runner readiness report to the exact source revision and fail readiness when that identity is absent or malformed.
- Re-run audio-builder, audio-target, and certification-archive readiness inside the same formal Product Certification execution, and hash-bind builder/target readiness into the v4 certification evidence manifest.
- Keep archive readiness alongside the immutable lifecycle receipt and attest both artifacts. No DSP behavior, acoustic threshold, HIL policy, resource envelope, or shipping acceptance threshold is changed.

# 2.0.0

- Hard-cut the public SDK at a new major-version boundary; v2 intentionally provides no source or binary compatibility aliases for removed v1 generational APIs.
- Collapse build identity to one complete `ap_build_info_t` returned by `ap_build_info()`; remove the parallel build-info v2 surface.
- Collapse Linux runtime integration to one API generation: `ap_runtime_open()`, `ap_runtime_submit_frame()` and `ap_runtime_read_metrics()` with the current options, frame metadata, command, critical-state and full long-running metric contracts.
- Remove runtime `init/init_ex`, `submit/submit_ex`, metrics v1/v2/v3 public generations and their exported compatibility symbols.
- Make product-certification records schema-v4-only; historical v2/v3 records remain historical release artifacts but are no longer accepted by the current validator or current shipping workflow.
- Replace the v1.1.1 additive ABI gate with a v2 hard-cut symbol/header contract; after v2.0.0 is released, later 2.x releases use v2.0.0 as their ABI baseline.
- Migrate native tests, fuzz targets, benchmarks, diagnostics, installed-SDK consumers and the real ALSA/HIL runtime path to the single v2 API.
- Harden SYNC correlation tracking against ambiguous periodic peaks and require three consistent observations before committing a large correlation-only route jump; trusted timestamps and explicit path-change notifications remain authoritative.
- Reset all time-dependent pipeline state on declared stream discontinuity and add metamorphic coverage that the post-discontinuity algorithm state matches a fresh pipeline.
- Replace process-global runtime `mlockall()` with best-effort bounded locking of the caller-owned runtime/pipeline arenas and expose direct multi-level quality downgrades through `AP_EVENT_QUALITY_DEGRADED`.
- Add the conservative `ssc305-cortex-a32-low` 16 kHz/2-mic/60 ms-delay/64 ms-AEC-tail/queue-4 profile, make BF direction tracking an explicit build capability, and export its effective state through generated build info.
- Restore v2 control-plane behavioral coverage with dedicated pipeline-control/runtime-extended tests; the integrated hardening pre-commit gate measured 92.8% source line coverage without lowering the 90% requirement.
- No acoustic acceptance threshold, HIL trust boundary or shipping-certification threshold is relaxed by this release; real product evidence remains separate from hosted software verification.

# 1.6.1

- Add a shared fail-closed `tools/runner_preflight.py` contract for `audio-validation`, `audio-builder`, `audio-target`, and `certification-archive` self-hosted roles; `READY` is infrastructure readiness only and never acoustic/HIL/product evidence.
- Add the manually dispatched Trusted Runner Readiness workflow so lab machines can be validated against an exact source ref before allocating public validation, 8/24 h HIL, or 72 h shipping certification work.
- Make Compact/Full public validation capture the `audio-validation` runner readiness report in the sealed evidence bundle before dataset verification or acoustic execution.
- Make HIL validate and seal `audio-target` runner readiness before board preflight, and classify missing runner prerequisites as `INFRA_FAILURE` rather than product/HIL failures.
- Add one trusted-runner activation runbook covering public validation, HIL enablement, shipping builder/toolchain readiness, lifecycle archive readiness, and readiness invalidation after machine/input changes.
- No DSP, public C API/ABI, acoustic thresholds, resource envelopes, or shipping-certification acceptance thresholds change in this maintenance release.

# 1.6.0

- Close the main-branch performance bypass: PR verification compares `origin/main` to the candidate while main push verification compares the exact `event.before` revision to `HEAD`; paired core/NS/resampler/runtime performance gates now run on main as part of FULL verification.
- Establish one hosted resource source of truth in `ci/resource-baseline.json`, generate `docs/generated/RESOURCE_BASELINE.md`, and make CI re-measure/diff the generated JSON and Markdown so resource values cannot silently drift across API/Performance/Platform documentation.
- Replace pre-1.0 development language with the stable 1.x ABI policy and keep API evolution additive/versioned.
- Promote shipping certification to schema v4 with a checked-in shipping-approved Cortex-A32 LOW policy, explicit 72 h minimum soak, and hard rejection of example/not-for-shipping policies.
- Split product certification across `audio-builder`, `audio-target`, and `certification-archive`: exact shipping compiler/sysroot/CFLAGS build, artifact deployment, build/deployed/executed SHA-256 equality, real target benchmark/route soak, evidence attestation, and immutable product-lifecycle archive receipt validation.
- Make HIL absence visible instead of silently skipped for scheduled/post-release tiers; real HIL/acoustic/thermal/power evidence remains mandatory and is never synthesized by hosted CI.
- Add `WARMING_UP`/`MATURE` historical-trend semantics so a passing short history cannot be described as a statistically mature gate; 30 comparable history samples are required for maturity.
- Add repository-governance audit tooling for PR-only main integration, strict required `summary`, deletion/non-fast-forward protection and protected `v*` tags, while keeping platform Ruleset/immutable-release enablement an explicit administrative prerequisite rather than a repository claim.
- Add acoustic-upgrade decision tooling: advanced BF/calibration/wind/mic-health/drift work is eligible only when real shipping acoustic evidence violates the approved policy; passing evidence preserves the low-compute baseline.
- No architecture redesign or speculative DSP expansion is introduced by this release; product-final status still requires enforced GitHub governance plus real shipping-board/HIL/certification evidence.

# 1.5.0

- Rework PR verification into mandatory Fast Gate -> impact-aware Full Gate while forcing every `main` push through the complete release verification graph.
- Add conservative `ci_impact.py` dependency routing with unknown/public/build/test-infrastructure changes expanding to FULL, plus dynamic composition, Arm, backend, performance, ALSA, ABI and extended matrices.
- Replace repeated ARM/QEMU/ALSA/static-analysis package installation with a smoke-tested GHCR toolchain image pinned by immutable digest; add content-addressed `ccache` reuse without caching test or certification results.
- Add stable CI failure taxonomy, acoustic failure reproducer bundles, Nightly 100-run flaky sentinel and median/MAD historical CPU/latency/acoustic trend gates.
- Add metamorphic/property DSP contracts for deterministic reset/replay, silence stability and topology invariants.
- Add real-route accelerated fault injection for codec/PCM restart, render gaps and CPU stalls while keeping nominal certification evidence fault-free.
- Add HIL board metadata, preflight, cleanup and SHA-256 evidence sealing with `INFRA_FAILURE` separated from product/HIL failures.
- Add tiered trusted-hardware soak: accelerated PR 10 min, Nightly 1 h, Release 8 h, Weekly 24 h and Certification 72 h. Scheduled/post-release HIL is explicitly gated by `HIL_ENABLED=true`, and untrusted public PR code never auto-runs on self-hosted product boards.
- Add permanent CI toolchain-image rebuild workflow and formal English/Chinese testing/HIL operations documentation.
- No hosted, cross-build or QEMU result is promoted to a real product-board certification claim; shipping certification still requires real target evidence.

# 1.4.0

- Add additive build identity v2 with exact source revision, compiler, target triple, build type and SHA-256 configuration digest while preserving the frozen 1.x `ap_build_info_t` layout.
- Make `ap_bench` route-geometry aware so target CPU/latency evidence measures the shipping sample rate and microphone count instead of an implicit 16 kHz/2-mic graph.
- Turn Product Certification into an `audio-target` self-hosted measurement workflow: exact target build, DSP benchmark, RSS/thermal/power sampling, real ALSA-route soak, immutable evidence packaging and strict policy validation.
- Upgrade new certification records to schema v3 with certification-binary hashes and materialized evidence size/SHA-256 revalidation; historical v2 records remain accepted.
- Make real ALSA route soak expose XRUN recovery, queue/drop/overrun/failure and runtime p50/p95/p99/critical telemetry; synthetic runtime soak is no longer accepted as product-route evidence.
- Keep private real-product acoustic results and corpus manifests external; the workflow refuses to manufacture hosted acoustic evidence or substitute missing power/thermal measurements.

# 1.3.0

- Add a validation-grade self-validation layer with explicit `regression`, `validation-grade`, `validation-grade-blind`, and `product-certified` trust boundaries.
- Pin Microsoft AEC Challenge and DNS Challenge source revisions plus OpenSLR SLR28 metadata; require local SHA-256 sealing/checksum-index verification before public data can contribute to validation-grade evidence.
- Add deterministic multi-scenario regression corpus generation and a dependency-free evaluator for SI-SDR, SI-SDR improvement, AEC render-correlation reduction, ERLE, VAD F1, dynamic echo-path changes, and stream discontinuities.
- Add public AEC/DNS/SLR28 corpus adapters, HMAC blind holdout splitting with repository-external keys, hash-bound validation reports/evidence manifests, and a self-hosted `audio-validation` workflow.
- Extend `ap_process_pcm` with offline per-frame metrics JSONL and deterministic control-event injection without changing the core DSP ABI.
- Gate every PR/main on deterministic self-validation, run independent seeds nightly, and publish a clearly regression-only validation-smoke report alongside release SDK/source/SBOM artifacts.

# 1.2.0

- Close runtime async failure semantics: failed DSP submissions publish a bounded completion status when output capacity exists, increment failure counters, emit `AP_EVENT_PIPELINE_ERROR`, and latch ERROR/FATAL state independently from the event queue.
- Add additive runtime metrics v3 with pipeline-failure, critical-event, and sampled CPU-migration telemetry.
- Bind product certification records to exact policy/corpus/evidence bytes and add `ap_certify.py` plus machine-readable evidence/corpus manifests.
- Add ABI/API compatibility comparison against released v1.1.1, expanded runtime/recorder fuzzing, deterministic SPDX SBOM generation, reproducible release packaging, and supply-chain attestation hooks.

# Changelog

## Unreleased

- Reject ambiguous periodic SYNC peaks and confirm large route changes before resetting AEC.
- Reset all time-dependent DSP state on stream discontinuity.
- Replace process-global `mlockall()` with bounded runtime/pipeline arena locking.
- Report direct multi-level quality downgrades accurately.
- Add a conservative SSC305 Cortex-A32 LOW build profile with fixed-direction BF.

All notable changes are recorded here. The project follows semantic versioning. Starting with 1.0.0, documented public API/ABI and package contracts are treated as stable within the 1.x line; incompatible changes require a new major version.

## [Unreleased]

- SKU-specific Cortex-A7/A32/AArch64 board certification may be added independently of the software release line and does not block the repository SDK release.

## [1.1.1] - 2026-08-29

- validate Flight Recorder rate/frame/channel geometry and reject runtime/recorder mismatches before diagnostic copies;
- make Flight Recorder defaults metrics-only so private microphone/render/output PCM is explicit opt-in;
- reject unknown/invalid runtime commands before enqueue and surface apply-time tuning rejection as a bounded diagnostic event;
- consolidate PR/main verification behind one `Verify` workflow, include runtime in coverage/static analysis and execute runtime tests under Arm QEMU;
- gate Release on a successful exact-SHA main Verify run, add provenance attestations and pin third-party Actions to immutable commit SHAs with Dependabot maintenance;
- require explicit per-SKU certification policy plus CPU/RSS/latency/thermal/power/acoustic/soak thresholds for `product-certified` evidence;
- package LICENSE, third-party notice, README and changelog in the installed SDK.

## [1.1.0] - 2026-08-28

- add an additive, size/versioned runtime control plane for frame metadata, hardware timestamps, stream discontinuities, echo-path changes, reset, quality and tuning without changing the frozen 1.x public struct layouts;
- preserve DSP timeline continuity under output backpressure: a full output queue now drops only publication while AEC/SYNC/NS/AGC/VAD state continues to advance every accepted capture frame;
- extend long-running runtime observability with lock-free 32-bit-atomic-backed 64-bit counters, queue high-water marks, discontinuity/gap/timestamp counters, actual RT scheduler state and fixed-histogram DSP p50/p95/p99;
- harden Linux RT setup with validated CPU affinity, optional worker stack sizing/thread naming/mlock and observable non-fatal setup failures;
- add bounded fixed-size runtime events plus a caller-owned pre/post-roll Flight Recorder; event delivery may drop under pressure but recorder triggering is independent of event-ring capacity;
- add the versioned `.apd` dump format and PC-side `apdump`/`apreplay` tooling, with CI that generates, parses, extracts and bit-exact replays deterministic dumps;
- expand acoustic evaluation to 1/2-mic and capture-only/full-duplex cases with enforceable case thresholds, and repair the processor CLI so the evaluation runner's sample-rate/mic geometry is actually honored;
- strengthen SKU certification so `product-certified` requires concrete target performance/acoustic/artifact/8 h soak evidence plus semantic p95/p99/XRUN/overrun/drop gates;
- stabilize Activity/DTD with attack/release energy tracking and far-end/double-talk hysteresis; make MDF/NLMS adaptation convergence-aware so steady far-end-only operation reduces adaptation work and double-talk/reference loss immediately restores fast cadence;
- consume fractional SYNC drift residue with linear reference interpolation and replace delay-search square-root correlation with equivalent squared normalized correlation;
- retain resource ceilings after productization: current hosted GCC references are pipeline full=78,096 B, LOW=46,928 B, TINY=25,408 B, RAW=1,064 B and runtime full=32,632 B, TINY=5,080 B;
- install the diagnostics public header together with the Linux runtime SDK and promote the project package version to 1.1.0.

The 1.1.0 public surface is additive. Existing 1.0 configuration, metrics, runtime configuration and runtime metrics structure layouts are not changed.

## [1.0.0] - 2026-08-28

- promote the validated low-compute Arm speech pipeline and standalone DSP module SDK to the first stable product release;
- freeze the public 10 ms PCM/frame contract, caller-owned state/alignment/error semantics, topology-safe stage-mask composition and standalone module lifecycle as the 1.x compatibility baseline;
- freeze the build/product composition model: `AP_MODULES`, build geometry caps, MDF/NLMS, EMA/MCRA, SCALAR/NEON, BANDLIMITED/FAST and precise/fast-math selectors remain explicit compile-time product choices;
- ship CMake package exports and pkg-config metadata with clean-prefix consumer validation;
- ship race-safe Linux SPSC runtime ownership, TSan coverage, resource/RAM/ELF pruning gates, QEMU Arm execution, coverage/static-analysis/nightly fuzz automation and acoustic-evaluation/certification schemas;
- ship the BANDLIMITED boundary resampler, timestamp observation, echo-path-change notification, reusable Activity/DTD module and corrected ERLE convergence telemetry;
- ship reproducible GitHub release automation that builds/tests/installs/packages/checksums before creating the annotated tag and Release assets;
- retain target-board CPU/thermal/power/8 h soak and private acoustic-corpus measurements as per-SKU certification records rather than prerequisites for the software SDK release.

No DSP, public API, ABI, resource-envelope or acoustic-behavior changes are introduced by the 1.0.0 promotion relative to the validated 0.7.1 code line; 1.0.0 establishes the stable support contract for that validated productized implementation.

## [0.7.1] - 2026-08-28

- create annotated release tags only after build, test, SDK installation, packaging and checksum generation have all succeeded;
- close the release/main reproducibility gap introduced by the v0.7.0 release-promotion workflow fix;
- no DSP, API, ABI, resource-envelope or acoustic-behavior change relative to the validated v0.7.0 code line.

## [0.7.0] - 2026-08-28

- make the bandlimited boundary resampler the formally gated production default while preserving the explicit FAST validation fallback;
- enforce fixed-ratio anti-alias/passband contracts for 8/16 kHz internal DSP paths across supported device rates;
- formalize capture/render timestamp observation and explicit echo-path-change notification as synchronization/AEC reset contracts;
- add a repository acoustic-evaluation manifest/schema/runner so private product corpora can use the same metric interface without being committed to the repository;
- add dedicated Audio Quality Gates covering bandlimited/FAST resampling, synchronization/route-change semantics and the acoustic-eval self-test.

The repository audio-quality gate is synthetic/contract validation. Real robot far-end, double-talk, motor-noise, enclosure/path-change and product microphone/speaker corpus certification remains per shipping SKU and is not inferred from hosted CI.

## [0.6.0] - 2026-08-28

- formalize compile-time geometry caps for maximum I/O/internal rate, microphone count, render delay, AEC tail and runtime queue depth;
- make LOW/TINY/RAW builds physically reduce pipeline resident RAM rather than only reducing runtime work;
- prune Linux runtime queue storage from the selected maximum I/O geometry and queue depth;
- keep standalone module adapters out of full-pipeline unity batches so the linker can drop unused public wrappers;
- add final-consumer ELF pruning verification instead of treating static-library size as a ROM claim;
- add absolute hosted GCC RAM ceilings: full <=80,000 B, LOW <=50,000 B, TINY <=28,000 B, RAW <=2,048 B; runtime full <=32,768 B and TINY <=8,192 B.

Current hosted GCC reference measurements are pipeline full=78,072 B, LOW=46,904 B, TINY=25,384 B, RAW=1,064 B and runtime full=31,824 B, TINY=4,464 B. These are CI resource-contract measurements, not target-board CPU/performance claims.

## [0.5.0] - 2026-08-28

- eliminate unsynchronized Linux runtime reads of worker-owned pipeline telemetry and require ThreadSanitizer coverage;
- add consistent finite/NaN/Inf configuration validation and negative contracts;
- tighten ERLE telemetry to valid AEC far-end-only, non-double-talk convergence epochs;
- promote Activity/DTD to a standalone reusable module shared by high-level and standalone AEC integration;
- add explicit timestamp observation and echo-path-change notification contracts;
- normalize standalone module reset/frame/lifecycle semantics;
- add build fingerprinting for backend, SIMD, fast-math and compiled-envelope diagnostics.

## [0.4.0] - 2026-08-27

- add static pipeline composition and standalone DSP module APIs;
- physically prune omitted module translation units and state;
- add RAW, voice-front-end, AEC-only and NS-only composition contracts.

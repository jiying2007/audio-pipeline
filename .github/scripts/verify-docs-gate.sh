#!/bin/sh
# One offline documentation/assurance gate for docs-only and full verification.
# I010 is terminal: validate the current registry, never require retired live inputs.
set -eu

python3 tests/validation/frontend_evolution/test_contracts.py
python3 -B tests/validation/frontend_evolution/test_dechorate_rir_gap.py
python3 scripts/ci_impact.py --self-test
python3 -B tools/codex_assets/acoustic_lab/check_registry.py
python3 -B tools/codex_assets/acoustic_lab/test_registry.py
python3 tests/validation/test_aec_source_paths.py
python3 tests/validation/test_aec_optimizer_source_roles.py
python3 tests/test_research_ci_boundary.py
python3 tests/test_research_certification_code_boundary.py
python3 tests/test_research_hil_boundary.py
python3 tests/test_research_runner_boundary.py
python3 tests/test_research_toolchain_boundary.py
python3 tests/validation/test_immutable_whitespace.py
python3 tests/validation/frontend_evolution/test_device_capture.py
python3 scripts/research_github_governance.py --self-test
python3 scripts/resource_baseline.py --self-test
python3 scripts/docs_consistency.py --self-test
python3 tests/test_ci_evidence_transport.py
python3 scripts/research_registry.py --self-test
python3 scripts/qualification_fingerprint.py --self-test
python3 .github/research/continuous-optimization/hosted-validation/public_candidate_pair.py --source-root . --self-test
python3 .github/program/acoustic_terminal_registry.py --self-test
python3 .github/program/acoustic_terminal_registry.py --check
python3 tests/validation/i010_ns_vad_observation.py --self-test
python3 tests/validation/i010_apply_vad_pre_ns_candidate.py --self-test
python3 tests/validation/i010_vad_pre_ns_candidate.py --self-test
python3 .github/research/continuous-optimization/source_candidate_authority_v2.py --self-test
python3 .github/research/continuous-optimization/source_candidate_execution_v2_contract.py --self-test --check
python3 -m json.tool .github/research/evidence-index.json >/dev/null
python3 -m json.tool .github/research/qualification-policy.json >/dev/null
python3 scripts/docs_consistency.py
python3 tests/validation/frontend_evolution/test_libfvad_reference.py
python3 tests/validation/frontend_evolution/array_qualification.py --self-test
python3 tests/validation/frontend_evolution/test_speech_spatial.py
python3 tests/validation/frontend_evolution/doa_observability_a0.py --self-test
python3 tests/validation/frontend_evolution/doa_gccphat_a1.py --self-test
python3 tests/validation/frontend_evolution/realman_source_metadata_d0.py --self-test
python3 tests/validation/frontend_evolution/realman_val_csv_d1.py self-test
python3 tests/validation/frontend_evolution/realman_scene_tree_d2_s0.py self-test
python3 tests/validation/frontend_evolution/realman_single_archive_d2_s1.py self-test
python3 tests/validation/frontend_evolution/realman_flac_quartets_d2_s2.py self-test
python3 tests/validation/frontend_evolution/realman_flac_decoder_toolchain_d2_t0.py self-test
python3 tests/validation/frontend_evolution/realman_pcm_reference_d2_s3r.py self-test
python3 tests/validation/frontend_evolution/realman_timebase_authority_d2_s4.py self-test
python3 tests/validation/frontend_evolution/realman_pypdf_toolchain_d2_s5_t0.py self-test
python3 tests/validation/frontend_evolution/realman_paper_clock_witness_d2_s5r.py self-test
python3 tests/validation/frontend_evolution/realman_gym_lag_diagnostic_d2_s6.py self-test
python3 tests/validation/frontend_evolution/fe09_array_abi_contract_r1.py --self-test
python3 tests/validation/frontend_evolution/fe09_array_abi_contract_r1.py --check
# Bind the reviewed patch-maintenance bytes, then run both original preflights
# and their negatives on exact reconstructed historical source copies.
python3 tests/validation/frontend_evolution/fe09_runtime_maintenance_rebind.py --self-test --check
python3 tests/validation/frontend_evolution/fe09_b1a_ingress_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b1b0_src_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b1b1_single_bf_qualification.py --self-test
# Preserve six original scientific self-tests and verify the versioned
# historical/current source boundary plus its independent receipt negatives.
python3 tests/validation/frontend_evolution/fe09_runtime_source_boundary.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t2b_b0_capture_only_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t2b_b1s0_owner_spsc_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t2b_b1s1_source_chunks_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t2c0_quiescent_fallback_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t3s0_resource_census_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t3s1_compact_handoff_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t3s2a_atomic_spool_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t3s2b0_manifest_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t3s2b1a_immutable_root_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t3s2b1bf0_seq17_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t3s2b1ba1_anchor_root_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_b2s3_t3s2b1ba2_finite_retirement_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_qualification.py --self-test
python3 tests/validation/frontend_evolution/test_fe09_same_run_artifact_visibility.py
python3 tests/validation/frontend_evolution/test_fe09_same_run_artifact_download.py
python3 tests/validation/frontend_evolution/test_fe09_t2f0_archive_readiness.py
python3 tests/validation/frontend_evolution/test_fe09_t2a_archive_readiness.py
python3 tests/validation/frontend_evolution/test_speech_download_retry.py
python3 tests/validation/frontend_evolution/test_speech_source_stage_budget.py
python3 tests/validation/frontend_evolution/test_speech_source_recovery.py
python3 tests/validation/frontend_evolution/test_spatial_source_cache.py
python3 tests/validation/frontend_evolution/speech_pinned_snapshot.py --self-test
python3 tests/validation/frontend_evolution/test_fe09_b3_f0_deadline_r1.py
# R2 T1 verifies the separately preregistered 2/4-file source identity, never
# runs B3/F0 DSP nor inherits its historical R1 scientific verdict.
python3 tests/validation/frontend_evolution/fe09_b3_f0_r2_source_admission.py --self-test
# R11 preserves old source gates and their rejection of newer versions. Its
# source-only registration never turns historical results into current results.
if grep -qxF 'project(audio_pipeline VERSION 2.3.67 LANGUAGES C)' CMakeLists.txt; then
  python3 tests/validation/frontend_evolution/fe09_b3_f0_r12_source_admission.py --check-current
else
  python3 tests/validation/frontend_evolution/fe09_b3_f0_r11_source_admission.py --check-current
fi
# R2 T2 executor source audit only: both derivations retain byte-exact R1
# scientific functions and immutable resource/error budgets; NO DSP is run.
# Source-only T3 verifier: runs original immutable T2 on frozen R2 and
# admits exactly one independently registered C timing identity correction.
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_r2_t3_timing_identity_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r2_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r2_qualification.py --self-test
# R3 admits only the exact reviewed 2.3.59 audit source. These checks prove
# source identity and unchanged scientific code; they execute no B3/F0 DSP.
python3 tests/validation/frontend_evolution/fe09_b3_f0_r3_source_admission.py --self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_r3_derivation_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r3_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r3_qualification.py --self-test
# R4 registers only the exact 2.3.60 file-I/O source. R1/R2/R3 checks above
# remain unchanged, including R3's rejection of 2.3.60. No DSP runs here.
python3 tests/validation/frontend_evolution/fe09_b3_f0_r4_source_admission.py --self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_r4_derivation_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r4_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r4_qualification.py --self-test
# R5 registers the exact offline-PCM candidate; prior source/measurement identities remain intact.
python3 tests/validation/frontend_evolution/fe09_b3_f0_r5_source_admission.py --self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_r5_derivation_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r5_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r5_qualification.py --self-test
# Independently reviewed provenance-path correction; historical R5 remains immutable.
python3 tests/validation/frontend_evolution/fe09_b3_f0_r5_path_r1_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r5_path_r1_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r5_path_r1_qualification.py --self-test
# Independently reviewed identity derivatives; no DSP or F1/A3 execution here.
python3 tests/validation/frontend_evolution/fe09_b3_f0_r6_source_admission.py --self-test
python3 tests/validation/frontend_evolution/fe09_dualmic_r6_derivation_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r6_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r6_qualification.py --self-test
# R7 adds exact 2.3.63 identity only; R6 and every earlier check stay intact.
python3 tests/validation/frontend_evolution/fe09_b3_f0_r7_source_admission.py --self-test
python3 tests/validation/frontend_evolution/fe09_dualmic_r7_derivation_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r7_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r7_qualification.py --self-test
# R8 preserves prior exact gates; only the live routing test gains the new version.
python3 tests/validation/frontend_evolution/fe09_b3_f0_r8_source_admission.py --self-test
python3 tests/validation/frontend_evolution/fe09_dualmic_r8_derivation_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r8_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r8_qualification.py --self-test
# R9 preserves the R8 source and derivation tests; live 2.3.64 now requires the LF correction.
python3 tests/validation/frontend_evolution/fe09_dualmic_r8_derivation_contract.py --method-self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_r9_source_admission.py --self-test
python3 tests/validation/frontend_evolution/fe09_dualmic_r9_derivation_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_dualmic_r9_derivation_contract.py --method-self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r9_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r9_qualification.py --self-test
python3 tests/validation/frontend_evolution/test_fe09_dualmic_r9_routes.py
# R9 selector bodies and original negative tests stay exact; R10 tests execute
# the complete new dispatcher, including the previously unknown source version.
python3 tests/validation/frontend_evolution/fe09_b3_f0_r10_source_admission.py --self-test
python3 tests/validation/frontend_evolution/fe09_dualmic_r10_derivation_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_dualmic_r10_derivation_contract.py --method-self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r10_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r10_qualification.py --self-test
python3 tests/validation/frontend_evolution/test_fe09_runtime_2365_routes.py
python3 tests/validation/frontend_evolution/test_fe09_r10_source_entries.py --self-test
# R11 adds exact validation-maintenance identities; all R10 checks stay intact.
python3 tests/validation/frontend_evolution/fe09_b3_f0_r11_source_admission.py --self-test
python3 tests/validation/frontend_evolution/fe09_dualmic_r11_derivation_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_dualmic_r11_derivation_contract.py --method-self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r11_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r11_qualification.py --self-test
python3 tests/validation/frontend_evolution/test_fe09_validation_2366_routes.py
python3 tests/validation/frontend_evolution/test_fe09_r11_source_entries.py --self-test
# R12 adds exact F10 identities; all R11 checks stay intact.
python3 tests/validation/frontend_evolution/fe09_b3_f0_r12_source_admission.py --self-test
python3 tests/validation/frontend_evolution/fe09_dualmic_r12_derivation_contract.py --self-test
python3 tests/validation/frontend_evolution/fe09_dualmic_r12_derivation_contract.py --method-self-test
python3 tests/validation/frontend_evolution/fe09_b3_f0_deadline_r12_qualification.py --self-test
python3 tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r12_qualification.py --self-test
python3 tests/validation/frontend_evolution/test_fe09_f10_2367_routes.py
python3 tests/validation/frontend_evolution/test_fe09_r12_source_entries.py --self-test
source_version=$(sed -n 's/^project(audio_pipeline VERSION \([^ ]*\) LANGUAGES C)$/\1/p' CMakeLists.txt)
# R12_SELECTION_F1_A3_BEGIN
if [ "$source_version" = 2.3.67 ]; then
  f1_source=tests/validation/frontend_evolution/fe09_f1_r9_source_bridge.py
  f1_build=tests/validation/frontend_evolution/fe09_f1_r9_build.py
  a3_static=tests/validation/frontend_evolution/fe09_a3_r8_static_build.py
  f1_output=f1-r9-t1
  a3_output=a3-r8-t1
else
# R11_SELECTION_F1_A3_BEGIN
if [ "$source_version" = 2.3.66 ]; then
  f1_source=tests/validation/frontend_evolution/fe09_f1_r8_source_bridge.py
  f1_build=tests/validation/frontend_evolution/fe09_f1_r8_build.py
  a3_static=tests/validation/frontend_evolution/fe09_a3_r7_static_build.py
  f1_output=f1-r8-t1
  a3_output=a3-r7-t1
else
# R10_SELECTION_F1_A3_BEGIN
if [ "$source_version" = 2.3.65 ]; then
  f1_source=tests/validation/frontend_evolution/fe09_f1_r7_source_bridge.py
  f1_build=tests/validation/frontend_evolution/fe09_f1_r7_build.py
  a3_static=tests/validation/frontend_evolution/fe09_a3_r6_static_build.py
  f1_output=f1-r7-t1
  a3_output=a3-r6-t1
elif [ "$source_version" = 2.3.56 ] || [ "$source_version" = 2.3.57 ] ||
     [ "$source_version" = 2.3.58 ] || [ "$source_version" = 2.3.59 ] ||
     [ "$source_version" = 2.3.60 ] || [ "$source_version" = 2.3.61 ] ||
     [ "$source_version" = 2.3.62 ] || [ "$source_version" = 2.3.63 ] ||
     [ "$source_version" = 2.3.64 ]; then
case "$source_version" in
  2.3.64)
    f1_source=tests/validation/frontend_evolution/fe09_f1_r6_source_bridge.py
    f1_build=tests/validation/frontend_evolution/fe09_f1_r6_build.py
    a3_static=tests/validation/frontend_evolution/fe09_a3_r5_static_build.py
    f1_output=f1-r6-t1
    a3_output=a3-r5-t1
    ;;
  2.3.63)
    f1_source=tests/validation/frontend_evolution/fe09_f1_r4_source_bridge.py
    f1_build=tests/validation/frontend_evolution/fe09_f1_r4_build.py
    a3_static=tests/validation/frontend_evolution/fe09_a3_r4_static_build.py
    f1_output=f1-r4-t1
    a3_output=a3-r4-t1
    ;;
  2.3.62)
    f1_source=tests/validation/frontend_evolution/fe09_f1_r3_source_bridge.py
    f1_build=tests/validation/frontend_evolution/fe09_f1_r3_build.py
    a3_static=tests/validation/frontend_evolution/fe09_a3_r3_static_build.py
    f1_output=f1-r3-t1
    a3_output=a3-r3-t1
    ;;
  *)
    f1_source=tests/validation/frontend_evolution/fe09_f1_r2_source_bridge.py
    f1_build=tests/validation/frontend_evolution/fe09_f1_r2_build.py
    a3_static=tests/validation/frontend_evolution/fe09_a3_r2_static_build.py
    f1_output=f1-r2-t1
    a3_output=a3-r2-t1
    ;;
esac
else
  echo "UNREGISTERED_F1_A3_SOURCE_VERSION:$source_version" >&2
  exit 2
fi
# R10_SELECTION_F1_A3_END
fi
# R11_SELECTION_F1_A3_END
fi
# R12_SELECTION_F1_A3_END
# Real committed source-only entry checks; no collector or compiler execution.
if [ "$source_version" = 2.3.67 ]; then
  python3 tests/validation/frontend_evolution/test_fe09_r12_source_entries.py --check-integration --execution-source "$(git -c "safe.directory=$PWD" rev-parse HEAD)"
elif [ "$source_version" = 2.3.65 ] || [ "$source_version" = 2.3.66 ]; then
  execution_source=$(git -c "safe.directory=$PWD" rev-parse HEAD)
  if [ "$source_version" = 2.3.66 ]; then
    python3 tests/validation/frontend_evolution/test_fe09_r11_source_entries.py \
      --check-integration --execution-source "$execution_source"
  else
    python3 tests/validation/frontend_evolution/test_fe09_r10_source_entries.py \
      --check-integration --execution-source "$execution_source"
  fi
fi
# F1-R2-T0 reconciles source identities only; no F1 cohort or provider request.
python3 tests/validation/frontend_evolution/test_fe09_f1_r2_source_bridge.py
python3 -O tests/validation/frontend_evolution/test_fe09_f1_r2_source_bridge.py
python3 -OO tests/validation/frontend_evolution/test_fe09_f1_r2_source_bridge.py
python3 "$f1_source" --check
# F1-R2-T1 compiles original private images only; never runs them.
python3 tests/validation/frontend_evolution/test_fe09_f1_r2_build.py
python3 -O tests/validation/frontend_evolution/test_fe09_f1_r2_build.py
python3 -OO tests/validation/frontend_evolution/test_fe09_f1_r2_build.py
if [ "${GITHUB_JOB:-}" = fast-code ]; then
  python3 "$f1_build" \
    --output "${RUNNER_TEMP:?}/${f1_output}-${GITHUB_RUN_ID:?}-${GITHUB_RUN_ATTEMPT:?}"
fi
# A3-R2-T0: pinned original 88 source bytes and current-tree differences only.
# No archived A3 source imports, C/DSP build, workflow or provider request.
python3 tests/validation/frontend_evolution/test_fe09_a3_r2_source_audit.py
python3 -O tests/validation/frontend_evolution/test_fe09_a3_r2_source_audit.py
python3 -OO tests/validation/frontend_evolution/test_fe09_a3_r2_source_audit.py
python3 tests/validation/frontend_evolution/fe09_a3_r2_source_audit.py --check
# A3-R2-T1: static ET_REL C objects only; never link/run original A3 targets.
python3 tests/validation/frontend_evolution/test_fe09_a3_r2_static_build.py
python3 -O tests/validation/frontend_evolution/test_fe09_a3_r2_static_build.py
python3 -OO tests/validation/frontend_evolution/test_fe09_a3_r2_static_build.py
if [ "${GITHUB_JOB:-}" = fast-code ]; then
  python3 "$a3_static" \
    --output "${RUNNER_TEMP:?}/${a3_output}-${GITHUB_RUN_ID:?}-${GITHUB_RUN_ATTEMPT:?}"
fi
# A3-R2-T2-S0: pure metadata syntax checks, no archived A3 guard/provider/target execution.
python3 tests/validation/frontend_evolution/test_fe09_a3_r2_metadata_json.py
python3 -O tests/validation/frontend_evolution/test_fe09_a3_r2_metadata_json.py
python3 -OO tests/validation/frontend_evolution/test_fe09_a3_r2_metadata_json.py
python3 .github/program/workflow_pin_only_scope.py --self-test
python3 .github/program/workflow_pin_only_replay_t1.py --self-test
python3 .github/program/workflow_pin_only_actual_tree_t1m1.py --self-test
python3 .github/program/bot714_metadata_observation_d1.py --self-test
# Retired PR833/dEchorate release-governance protocols are replayed only from
# their exact historical Git tree. No live observer, credential or Release API.
python3 tests/test_archived_governance.py
python3 -O tests/test_archived_governance.py
python3 -OO tests/test_archived_governance.py
python3 scripts/run_archived_governance_tests.py
python3 .github/program/workflow_pin_pr_consumer.py --self-test
# Live GitHub bot Git-object probe only when this very qualifier is modified
# in a PR. Avoid an external network dependency for unrelated Verify runs.
if [ "${GITHUB_EVENT_NAME:-}" = pull_request ]; then
  test "${GITHUB_BASE_REF:-}" = main
  # A pull_request checkout may expose only refs/pull/<n>/merge, not origin/main.
  # Its first immutable parent is the checked-out protected PR base tree.
  set -- $(git -c "safe.directory=$PWD" rev-list --parents -n 1 HEAD)
  test "$#" -eq 3
  case "$2" in
    *[!0123456789abcdef]*|'') echo 'M1_PR_BASE_OID_MALFORMED' >&2; exit 1 ;;
  esac
  test "${#2}" -eq 40
  changed_t1m1=$(git -c "safe.directory=$PWD" diff --name-only "$2...HEAD" -- \
    .github/program/workflow_pin_only_actual_tree_t1m1.py)
  if [ "$changed_t1m1" = .github/program/workflow_pin_only_actual_tree_t1m1.py ]; then
    python3 .github/program/workflow_pin_only_actual_tree_t1m1.py --probe-real --review 2026-10-24
  fi
fi

#!/usr/bin/env python3
"""Conservative change-aware CI selection for audio-pipeline.

Unknown paths always expand to the full matrix. The selector is an optimization
layer only; main pushes force the full verification graph. Public SDK/ABI
changes still require exact version review. A fixed allowlist of research-only
source catalogs and rights validators is SemVer-neutral but still receives the
full source, data-integrity and quality matrix, without commercial Release
approval. All unknown paths remain conservatively gated.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAINTENANCE_WORKFLOW_CONTRACT = ROOT / ".github/program/maintenance_workflow_contract.py"
DIFF_FILTER = "ACDMRTUXB"

FULL_COMPOSITIONS = [
    "composition-low", "composition-tiny", "composition-voice-frontend",
    "composition-raw", "composition-aec-only", "composition-ns-only",
    "composition-activity-only", "composition-fast-resampler",
]
FULL_ARM = [
    "armv7a-scalar", "cortex-a7-scalar", "cortex-a7-neon",
    "cortex-a32-neon", "aarch64-neon",
]
DSP_ARM = ["cortex-a7-neon", "cortex-a32-neon", "aarch64-neon"]

DOC_PREFIXES = ("docs/",)
DOC_FILES = {"README.md", "README.zh-CN.md", "CHANGELOG.md", "THIRD_PARTY.md", "LICENSE", "SECURITY.md"}
RESEARCH_REGISTRY_METADATA_FILES = {".github/research/evidence-index.json"}
PROGRAM_ARCHIVE_GOVERNANCE_FILES = {
    ".github/program/maintenance_workflow_contract.py",
    ".github/program/terminal_workflow_retirement.py",
    ".github/workflows/program-iteration.yml",
    "docs/program/terminal-workflow-retirement.json",
}
TUNING_SEARCH_WORKFLOW_FILES = {
    ".github/workflows/audio-quality-gates.yml",
    ".github/workflows/verify.yml",
    ".github/workflows/acoustic-tuning-iteration.yml",
    "scripts/ci_impact.py",
}
RELEASE_NEUTRAL_PREFIXES = (".github/", "ci/", "tests/", "fuzz/")
DEVICE_RESEARCH_FILES = {
    "tools/codex_assets/__init__.py",
    "tools/codex_assets/device_activity.py",
    "tools/codex_assets/device_alignment.py",
    "tools/codex_assets/device_capture.py",
    "tools/codex_assets/device_causal_guard.py",
    "tools/codex_assets/device_causal_residual_model.py",
    "tools/codex_assets/device_causal_residual_model_exact.py",
    "tools/codex_assets/device_current_innovation.py",
    "tools/codex_assets/device_current_measurement.py",
    "tools/codex_assets/device_downstream.py",
    "tools/codex_assets/device_dwell.py",
    "tools/codex_assets/device_exact_reference.py",
    "tools/codex_assets/device_field.py",
    "tools/codex_assets/device_frequency_ablation.py",
    "tools/codex_assets/device_guard_feedback.py",
    "tools/codex_assets/device_guard_invalidation.py",
    "tools/codex_assets/device_held_lag.py",
    "tools/codex_assets/device_innovation_noise_gate.py",
    "tools/codex_assets/device_magnitude_lower_bound.py",
    "tools/codex_assets/device_magnitude_lower_bound_matrix.py",
    "tools/codex_assets/device_multipath.py",
    "tools/codex_assets/device_noise_conditioned_protection.py",
    "tools/codex_assets/device_observability.py",
    "tools/codex_assets/device_online.py",
    "tools/codex_assets/device_path.py",
    "tools/codex_assets/device_post_ns_protection.py",
    "tools/codex_assets/device_power_attribution.py",
    "tools/codex_assets/device_reference_coherence.py",
    "tools/codex_assets/device_release_path_attribution.py",
    "tools/codex_assets/device_replay.py",
    "tools/codex_assets/device_reset.py",
    "tools/codex_assets/device_return.py",
    "tools/codex_assets/device_shadow.py",
    "tools/codex_assets/device_spectral_protection.py",
    "tools/codex_assets/device_stages.py",
    "tools/codex_assets/device_timing.py",
    "tools/codex_assets/device_transition.py",
    # FE-DUALMIC-STAGES-D1: isolated host research observer build, no SDK change.
    "tools/codex_assets/dualmic_stages_build.py",
}
# Standalone research build and offline replay only. Keep explicit paths so
# new sources still require classification. Full verification remains active.
ACOUSTIC_RESEARCH_FILES = {
    "research/CMakeLists.txt",
    "research/CMakePresets.json",
    "research/acoustic_lab/CMakeLists.txt",
    "research/acoustic_lab/benchmarks/timing.c",
    "research/acoustic_lab/include/acoustic_echo.h",
    "research/acoustic_lab/include/acoustic_enhancer.h",
    "research/acoustic_lab/include/acoustic_guard.h",
    "research/acoustic_lab/include/acoustic_render_cache.h",
    "research/acoustic_lab/include/acoustic_spectrum.h",
    "research/acoustic_lab/include/acoustic_stream.h",
    "research/acoustic_lab/models/learned_weights.h",
    "research/acoustic_lab/models/temporal_prior.h",
    "research/acoustic_lab/models/packed_prior.h",
    "research/acoustic_lab/src/core/enhancer.c",
    "research/acoustic_lab/src/core/stream.c",
    "research/acoustic_lab/src/echo/echo.c",
    "research/acoustic_lab/src/noise/spectrum.c",
    "research/acoustic_lab/src/speech/guard.c",
    "research/acoustic_lab/tests/test_echo.c",
    "research/acoustic_lab/tests/test_guard.c",
    "research/acoustic_lab/tests/test_partition.c",
    "research/acoustic_lab/tests/test_spectrum.c",
    "research/acoustic_lab/tests/test_stream.c",
    "research/acoustic_lab/tools/echo_runner.c",
    "research/acoustic_lab/tools/enhance_runner.c",
    "research/acoustic_lab/tools/guard_runner.c",
    "research/acoustic_lab/tools/spectrum_runner.c",
    "research/experiments/echo/echo_host.json",
    "research/experiments/echo/echo_initial.json",
    "research/experiments/echo/echo_numerics.json",
    "research/experiments/echo/echo_results.json",
    "research/experiments/echo/residuals.json",
    "research/experiments/frontend/guard_checks.json",
    "research/experiments/frontend/numerics.json",
    "research/experiments/partitioned/partition_results.json",
    "research/experiments/performance/arm_cost.json",
    "research/experiments/performance/host_timing.json",
    "research/experiments/performance/schedule_results.json",
    "research/experiments/end_to_end/chain101.json",
    "research/experiments/end_to_end/chain102.json",
    "research/experiments/end_to_end/chain103.json",
    "research/experiments/end_to_end/chain104.json",
    "research/experiments/end_to_end/chain105.json",
    "research/experiments/end_to_end/chain106.json",
    "research/experiments/end_to_end/chain107.json",
    "research/experiments/end_to_end/chain108.json",
    "research/experiments/end_to_end/chain109.json",
    "research/experiments/end_to_end/chain110.json",
    "research/experiments/end_to_end/chain111.json",
    "research/experiments/end_to_end/chain112.json",
    "research/experiments/end_to_end/chain113.json",
    "research/experiments/end_to_end/chain114.json",
    "research/experiments/end_to_end/chain115.json",
    "research/experiments/end_to_end/chain116.json",
    "research/experiments/end_to_end/chain117.json",
    "research/experiments/end_to_end/chain118.json",
    "research/experiments/end_to_end/chain119.json",
    "research/experiments/end_to_end/chain120.json",
    "research/experiments/end_to_end/chain121.json",
    "research/experiments/end_to_end/chain122.json",
    "research/experiments/end_to_end/chain123.json",
    "research/experiments/end_to_end/chain124.json",
    "research/experiments/end_to_end/chain125.json",
    "research/experiments/registry.json",
    "research/experiments/throughput/hundred_results.json",
    "research/experiments/throughput/rotation_results.json",
    "tools/codex_assets/acoustic_lab/__init__.py",
    "tools/codex_assets/acoustic_lab/chain_compare.py",
    "tools/codex_assets/acoustic_lab/check_registry.py",
    "tools/codex_assets/acoustic_lab/compare_schedule.py",
    "tools/codex_assets/acoustic_lab/echo_verify.py",
    "tools/codex_assets/acoustic_lab/gap_motion.py",
    "tools/codex_assets/acoustic_lab/guard_history_check.py",
    "tools/codex_assets/acoustic_lab/onset_trace.py",
    "tools/codex_assets/acoustic_lab/partition_verify.py",
    "tools/codex_assets/acoustic_lab/reference.py",
    "tools/codex_assets/acoustic_lab/residual_report.py",
    "tools/codex_assets/acoustic_lab/test_registry.py",
    "tools/codex_assets/acoustic_lab/timing_equivalence.py",
    "tools/codex_assets/acoustic_lab/tracking_stress.py",
    "tools/codex_assets/acoustic_lab/verify.py",
    "tools/codex_assets/acoustic_lab/wav.py",
    "tools/codex_assets/f10_background_attribution.py",
    "tools/codex_assets/f10_band_guard.py",
    "tools/codex_assets/f10_causal_fit.py",
    "tools/codex_assets/f10_common_replay.py",
    "tools/codex_assets/f10_dense_replay.py",
    "tools/codex_assets/f10_dual_window.py",
    "tools/codex_assets/f10_joined.py",
    "tools/codex_assets/f10_learned_guard.py",
    "tools/codex_assets/f10_onset_eval.py",
    "tools/codex_assets/f10_pending_check.py",
    "tools/codex_assets/f10_recorded_compare.py",
    "tools/codex_assets/f10_sparse_replay.py",
    "tools/codex_assets/f10_spatial_mix.py",
    "tools/codex_assets/f10_spatial_probe.py",
    "tools/codex_assets/f10_stationary.py",
    "tools/codex_assets/f10_temporal_guard.py",
    "tools/codex_assets/f10_wav.py",
    "tools/codex_assets/test_f10_causal.py",
    "tools/codex_assets/test_f10_dual_window.py",
    "tools/codex_assets/test_f10_learned_guard.py",
    "tools/codex_assets/test_f10_sparse_replay.py",
    "tools/codex_assets/test_f10_spatial_mix.py",
    "tools/codex_assets/test_f10_temporal_guard.py",
    "tools/codex_assets/test_f10_wav.py",
}
RELEASE_NEUTRAL_FILES = {
    "tools/codex_assets/__init__.py", "tools/codex_assets/immutable_whitespace.py",
    ".gitignore", ".gitattributes",
    "scripts/ci_impact.py", "scripts/docs_consistency.py",
    "scripts/github_governance.py",
    # Main branch protection restoration/audit, no product release controls.
    "scripts/bootstrap_github_governance.py",
    "scripts/research_github_governance.py",
    "scripts/run_archived_governance_tests.py",
    "scripts/public_surface_contract.py", "scripts/check-abi-contract.sh",
    "scripts/check-architecture.sh",
    "scripts/research_registry.py", "scripts/prepare_release.py",
    "scripts/release_manifest.py",
    # Tombstone path: deletion is research maintenance, resurrection is
    # rejected by docs/source boundary tests (never a release approval lane).
    "scripts/post_release_status.py",
    "scripts/qualification_fingerprint.py", "scripts/program.py",
    "scripts/test_history.py",
    "scripts/compare-runtime-perf.sh",
    # This exact orphaned helper -> research cross-toolchain replacement is
    # a source-neutral tool migration, not an SDK/DSP/ABI delivery change.
    # Deliberately do not exempt unknown scripts or target source files.
    "scripts/verify-shipping-toolchain.sh",
    "scripts/verify-research-toolchain.sh",
    # Standalone source-SHA and clean-worktree validation is research integrity.
    # Retire release-named helpers only via this exact-source allowlist.
    "scripts/verify-release-source.sh",
    "scripts/verify-research-source.sh",
    # Exact research-lab source-only retirement (#897): these file paths
    # affect operator-only Ansible/user-mode tooling, not DSP, installed API,
    # model outputs or product delivery. Unknown lab role/commands still
    # require SemVer and the full source checks reject restored product roles.
    "lab/ansible/inventory.example.yml",
    "lab/ansible/site.yml",
    "lab/scripts/labctl.py",
    # Source-license classification/profile labels only; full Verify remains.
    "lab/data-sources.lock.json",
    "lab/scripts/researchctl.py",
    "lab/ansible/roles/audio_builder/tasks/main.yml",
    "lab/ansible/roles/certification_archive/tasks/main.yml",
    # Research-only runner environment preflight: no DSP/runtime/public ABI or
    # product publication authority. Unknown tools still require SemVer and
    # this path still receives the conservative full Verify matrix.
    "tools/runner_preflight.py",
    # Research acoustic-threshold decisions do not modify published DSP/ABI.
    "tools/acoustic_upgrade_decision.py",
} | DEVICE_RESEARCH_FILES | ACOUSTIC_RESEARCH_FILES
RELEASE_NEUTRAL_VALIDATION_FILES = {
    # Canonical host-side transcript/event measurement for the explicitly
    # authorized dual-mic downstream study. No SDK, DSP or public ABI change;
    # the conservative full source/quality matrix still applies.
    "validation/tools/downstream_metrics.py",
    # Research-only authority v2 eliminates product terminal status. These
    # two exact canonical source paths have no commercial Release effect;
    # they still trigger conservative FULL validation and independent gates.
    # Exact bounded research source catalog/adapter migration; no SDK version bump.
    "validation/extended.datasets.lock.json",
    "validation/hosted_real.datasets.lock.json",
    "validation/tools/build_hosted_real_corpus.py",
    "validation/tools/extended_dataset_lock.py",
    "validation/tools/prepare_extended_validation.py",
    "validation/tools/build_extended_real_corpus.py",
    # Exact offline research corpus builder, never installed DSP/SDK.
    "validation/tools/build_aec_research_corpus.py",
    # Exact hosted AEC source catalog, scenario builder and diagnostic policy.
    # These alter research validation coverage, not installed DSP/SDK/ABI.
    "validation/tools/build_hosted_aec_corpus.py",
    "validation/hosted_aec.datasets.lock.json",
    "validation/policies/validation-hosted-aec-smoke.json",
    "validation/research-authority.json",
    "validation/tools/authority.py",
    # Exact host-side optimizer admission; no installed DSP/SDK change.
    "validation/tools/tuning_iteration.py",
    "validation/tools/tuning_iteration_engine.py",
    "validation/tools/tuning_replay.py",
    "validation/failure-replay/schema-v1.json",
    "validation/policies/validation-aec-transition-development.json",
    "validation/policies/validation-s003-dechorate-artifact-exclusion.json",
    "validation/tools/build_aec_transition_corpus.py",
    "validation/tools/build_dechorate_artifact_exclusion_corpus.py",
    "validation/tools/cross_source_artifact_exclusion.py",
    "validation/policies/validation-s003-slr31-subsig-transfer.json",
    "validation/tools/build_slr31_subsig_transfer_corpus.py",
    "validation/tools/slr31_subsig_transfer.py",
    "validation/tools/slr31_mic_mismatch_source_oracle.py",
    "validation/tools/hpf_aware_reference_oracle.py",
    "validation/tools/aec_metric_safe_evidence.py",
    "validation/tools/aec_transition_recovery_latency.py",
    "validation/tools/build_aec_stage_recovery_corpus.py",
    "validation/tools/aec_stage_recovery_decomposition.py",
    "validation/tools/aec_speaker_gain_ns_recovery_confirmation.py",
    "validation/tools/aec_recovery_variability_decomposition.py",
    "validation/tools/aec_recovery_measurement_resolution.py",
    "validation/tools/aec_recovery_window_geometry.py",
    "validation/tools/aec_recovery_100w50s_confirmation.py",
    "validation/tools/aec_recovery_rebaseline_100w50s.py",
    "validation/tools/aec_echo_path_res_ns_confirmation.py",
    "validation/tools/aec_echo_path_ns_state_decomposition.py",
    "validation/tools/aec_echo_path_recovery_sign_variability.py",
    "validation/tools/aec_echo_path_res_side_recovery.py",
    "validation/tools/aec_res_gain_contribution_decomposition.py",
    "validation/tools/aec_res_target_driver_decomposition.py",
    "validation/tools/aec_residual_energy_trajectory.py",
    "validation/tools/aec_joint_geometry_confirmation.py",
    "validation/tools/aec_residual_raw_coordinate_decomposition.py",
    "validation/tools/aec_residual_scale_geometry_decomposition.py",
    "validation/tools/aec_geometry_freeze_confirmation.py",
    "validation/tools/aec_geometry_signature_replay.py",
    "validation/policies/validation-s003-echo-path-res-ns-confirm.json",
    "validation/policies/validation-s003-res-gain-contribution.json",
    "validation/policies/validation-s003-speaker-gain-ns-recovery-confirm.json",
    "validation/policies/validation-s003-aec-stage-recovery.json",
    "validation/tools/mic_mismatch_downstream_transfer_review.py",
    "validation/tools/build_stage_interaction_corpus.py",
    "validation/tools/build_system_robustness_corpus.py",
    "validation/tools/stage_interaction_attribution.py",
    "validation/tools/stage_interaction_consistency.py",
    "validation/tools/stage_interaction_run.py",
    "validation/tools/system_robustness_attribution.py",
}
RELEASE_NEUTRAL_VALIDATION_PATTERNS = (
    re.compile(r"validation/tools/build_[A-Za-z0-9_]+_tuning_corpus\.py"),
    re.compile(r"validation/policies/validation-[A-Za-z0-9-]+-stage-tuning\.json"),
    re.compile(r"validation/tuning/search-spaces/[A-Za-z0-9._-]+\.json"),
    re.compile(r"validation/failure-replay/(?:catalog\.json|entries/[A-Za-z0-9._-]+\.json|supplemental/[A-Za-z0-9._-]+\.json)"),
)
VERSION_RE = re.compile(r"project\s*\([^)]*?VERSION\s+([0-9]+\.[0-9]+\.[0-9]+)", re.S)
VERSION_TOKEN_RE = re.compile(
    r"(project\s*\([^)]*?\bVERSION\s+)([0-9]+\.[0-9]+\.[0-9]+)", re.S
)
CHANGELOG_RE = re.compile(r"^#\s+([0-9]+\.[0-9]+\.[0-9]+)\s*$", re.M)


def validate_maintenance_workflow_contract() -> None:
    completed = subprocess.run(
        ["python3", str(MAINTENANCE_WORKFLOW_CONTRACT), "--self-test", "--check"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(
            "maintenance workflow contract failed:\n" + completed.stdout.strip()
        )


def changed_files(base: str, head: str) -> list[str]:
    out = subprocess.check_output(
        ["git", "diff", "--name-only", f"--diff-filter={DIFF_FILTER}", f"{base}...{head}"],
        text=True,
    )
    return [line.strip() for line in out.splitlines() if line.strip()]


def is_docs(path: str) -> bool:
    # Executable program contracts are governance, not documentation-only.
    if path.startswith("docs/program/") and not path.endswith(".md"):
        return False
    return path in DOC_FILES or path.startswith(DOC_PREFIXES) or path.endswith(".md")


HISTORICAL_CERTIFICATION_ONLY = {
    # Exact retired product-certification executables and read-only replay
    # validators: changing them does not change published DSP/SDK/ABI SemVer.
    "tools/ap_certify.py",
    "tools/certification_provenance.py",
    "certification/validate_record.py",
    "certification/validate_archive_receipt.py",
}


def is_release_neutral(path: str) -> bool:
    return (
        is_docs(path)
        or path in HISTORICAL_CERTIFICATION_ONLY
        or path in RELEASE_NEUTRAL_FILES
        or path.startswith("docs/program/")
        or path.startswith(RELEASE_NEUTRAL_PREFIXES)
        or path in RELEASE_NEUTRAL_VALIDATION_FILES
        or any(pattern.fullmatch(path) for pattern in RELEASE_NEUTRAL_VALIDATION_PATTERNS)
    )


def requires_tuning_search(paths: list[str]) -> bool:
    return any(
        path == "CMakeLists.txt"
        or path.startswith("cmake/")
        or path.startswith("src/")
        or path.startswith("include/")
        or path == "examples/process_pcm.c"
        or path.startswith("validation/")
        or path in TUNING_SEARCH_WORKFLOW_FILES
        for path in paths
    )


def parse_semver(value: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)", value)
    if not match:
        raise ValueError(f"invalid project SemVer: {value}")
    return tuple(int(item) for item in match.groups())


def git_text(ref: str, path: str) -> str:
    return subprocess.check_output(["git", "show", f"{ref}:{path}"], text=True)


def project_version(ref: str) -> str:
    match = VERSION_RE.search(git_text(ref, "CMakeLists.txt"))
    if not match:
        raise ValueError(f"project VERSION missing at {ref}")
    return match.group(1)


def changelog_version(ref: str) -> str:
    match = CHANGELOG_RE.search(git_text(ref, "CHANGELOG.md"))
    if not match:
        raise ValueError(f"top CHANGELOG version missing at {ref}")
    return match.group(1)


def normalized_cmake_version(text: str) -> str:
    normalized, count = VERSION_TOKEN_RE.subn(
        lambda match: match.group(1) + '<VERSION>', text, count=1
    )
    if count != 1:
        raise ValueError('CMake project VERSION token missing')
    return normalized


def cmake_version_only(base: str, head: str) -> bool:
    before = git_text(base, 'CMakeLists.txt')
    after = git_text(head, 'CMakeLists.txt')
    return (
        before != after
        and project_version(base) != project_version(head)
        and normalized_cmake_version(before) == normalized_cmake_version(after)
    )



def _tree_entry(ref: str, path: str) -> bytes:
    return subprocess.check_output(["git", "ls-tree", "-z", ref, "--", path])


def _verify_append_only_archive(
    base: str,
    head: str,
    paths: list[str],
    expected: dict[str, str],
) -> set[str]:
    if not set(expected).issubset(paths):
        return set()
    for path, expected_sha in expected.items():
        if _tree_entry(base, path):
            raise ValueError("archive receipt already exists on base: " + path)
        entry = _tree_entry(head, path)
        pattern = rb"100644 blob [0-9a-f]{40}\t" + re.escape(path.encode()) + rb"\x00"
        if not re.fullmatch(pattern, entry):
            raise ValueError("archive receipt is not an added regular text file: " + path)
        content = subprocess.check_output(["git", "show", f"{head}:{path}"])
        if hashlib.sha256(content).hexdigest() != expected_sha:
            raise ValueError("archive receipt digest mismatch: " + path)
    return set(expected)


def _i015_archive_registration(base: str, head: str, root: str) -> dict[str, str] | None:
    """Retain the original I015 base-trusted finalization registration."""
    manifest_path = ".github/program/i015-finalization.json"
    if not _tree_entry(base, manifest_path):
        return None
    before = git_text(base, manifest_path)
    if before != git_text(head, manifest_path):
        raise ValueError("archive registration changed across verification range")
    frozen = json.loads(before)
    run_id = frozen["run_id"]
    if root != frozen["archive_root"]:
        return None
    members = frozen["member_sha256"]
    names = {
        "SHA256SUMS", "build-info.txt", "compiler.txt", "contract.json",
        "corpora.txt", "diagnostic-infra-revision.txt", "probe.sha256",
        "result.json", "source-base-revision.txt", "summary.json",
    }
    if (type(run_id) is not int or run_id <= 0
            or root != f"validation/research/evidence/i015-{run_id}"
            or set(members) != names
            or any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
                   for value in members.values())):
        raise ValueError("invalid trusted-base archive registration")
    return {root + "/" + name: sha for name, sha in members.items()}


def _terminal_research_archive_registration(
    base: str,
    head: str,
    root: str,
) -> dict[str, str] | None:
    """Resolve a terminal research archive from an unchanged closure on base.

    A PR-head closure can never authorize its own release-neutral evidence copy.
    Only already-reviewed CLOSED_* result records from the trusted base are
    considered, and the closure itself must remain byte-identical on head.
    """
    prefix = ".github/research/continuous-optimization/development-v4"
    listing = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", base, "--", prefix],
        text=True,
    ).splitlines()
    matches: list[tuple[str, dict[str, str]]] = []
    for closure_path in listing:
        if not closure_path.endswith("-result.json"):
            continue
        try:
            before = git_text(base, closure_path)
            frozen = json.loads(before)
        except (subprocess.CalledProcessError, json.JSONDecodeError):
            continue
        original_result = frozen.get("original_result_path")
        if not isinstance(original_result, str) or not original_result.endswith("/result.json"):
            continue
        archive_root = original_result[:-len("/result.json")]
        if archive_root != root:
            continue
        if not _tree_entry(head, closure_path) or before != git_text(head, closure_path):
            raise ValueError("terminal research registration changed across verification range")

        execution = frozen.get("authoritative_execution")
        fresh = frozen.get("fresh_authority")
        boundary = frozen.get("authority_boundary")
        status = frozen.get("status")
        if (
            frozen.get("schema_version") != 1
            or not isinstance(status, str)
            or not status.startswith("CLOSED_")
            or not isinstance(execution, dict)
            or not isinstance(fresh, dict)
            or fresh.get("rerun_allowed") is not False
            or not isinstance(boundary, dict)
            or not boundary
            or any(value is not False for value in boundary.values())
        ):
            raise ValueError("invalid trusted-base terminal research registration")

        run_id = execution.get("run_id")
        artifact_id = execution.get("artifact_id")
        artifact_size = execution.get("artifact_size_bytes")
        artifact_sha = execution.get("artifact_sha256")
        members = execution.get("member_sha256")
        required_names = {"SHA256SUMS", "contract.json", "result.json", "summary.json"}
        packaging = frozen.get("artifact_packaging_review")
        packaging_missing: set[str] = set()
        packaging_defect_ok = False
        if isinstance(members, dict):
            packaging_missing = required_names - set(members)
            if packaging_missing:
                packaging_defect_ok = (
                    packaging_missing <= {"SHA256SUMS", "summary.json"}
                    and isinstance(packaging, dict)
                    and packaging.get("research_result_valid") is True
                    and packaging.get("packaging_step_failed_after_evaluator_success") is True
                    and packaging.get("rerun_required") is False
                    and packaging.get("synthetic_repair_authorized") is False
                    and packaging.get("original_artifact_member_count") == len(members)
                    and set(packaging.get("missing_members", [])) == packaging_missing
                    and execution.get("evaluator_result_valid") is True
                    and execution.get("evaluator_return_code") == 0
                )
        if (
            type(run_id) is not int
            or run_id <= 0
            or type(artifact_id) is not int
            or artifact_id <= 0
            or type(artifact_size) is not int
            or artifact_size <= 0
            or not isinstance(artifact_sha, str)
            or not re.fullmatch(r"[0-9a-f]{64}", artifact_sha)
            or not re.fullmatch(r"validation/research/evidence/[A-Za-z0-9._-]+-[0-9]+", root)
            or not root.endswith(f"-{run_id}")
            or not isinstance(members, dict)
            or not members
            or (packaging_missing and not packaging_defect_ok)
        ):
            raise ValueError("invalid trusted-base terminal research execution identity")
        expected: dict[str, str] = {}
        for name, digest in members.items():
            if (
                not isinstance(name, str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name)
                or not isinstance(digest, str)
                or not re.fullmatch(r"[0-9a-f]{64}", digest)
            ):
                raise ValueError("invalid terminal research member identity")
            expected[root + "/" + name] = digest
        matches.append((closure_path, expected))

    if len(matches) > 1:
        raise ValueError("multiple trusted-base terminal research registrations for archive root")
    return matches[0][1] if matches else None


def _durable_research_archive_registration(
    base: str,
    head: str,
    root: str,
) -> dict[str, str] | None:
    """Resolve one copy-only evidence archive from a trusted frozen manifest.

    The manifest and its reviewed authority record must already exist on base
    and remain byte-identical on head. A PR can therefore copy exact evidence
    bytes authorized by a prior review, but can never self-authorize its own
    release-neutral archive registration.
    """
    prefix = ".github/research/continuous-optimization/development-v4"
    listing = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", base, "--", prefix],
        text=True,
    ).splitlines()
    matches: list[tuple[str, dict[str, str]]] = []
    for manifest_path in listing:
        if not manifest_path.endswith(".json"):
            continue
        try:
            before = git_text(base, manifest_path)
            manifest = json.loads(before)
        except (subprocess.CalledProcessError, json.JSONDecodeError):
            continue
        if manifest.get("status") != "FROZEN_ARCHIVE_MANIFEST":
            continue
        if manifest.get("archive_root") != root:
            continue
        if not _tree_entry(head, manifest_path) or before != git_text(head, manifest_path):
            raise ValueError(
                "durable archive registration changed across verification range"
            )

        if manifest.get("schema_version") != 1:
            raise ValueError("invalid trusted-base durable archive schema")
        review_path = manifest.get("review_path")
        required_status = manifest.get("required_review_status")
        if (
            not isinstance(review_path, str)
            or not review_path.startswith(prefix + "/")
            or not review_path.endswith(".json")
            or not isinstance(required_status, str)
            or not required_status
            or not _tree_entry(base, review_path)
        ):
            raise ValueError("invalid trusted-base durable archive review identity")
        review_before = git_text(base, review_path)
        if not _tree_entry(head, review_path) or review_before != git_text(head, review_path):
            raise ValueError(
                "durable archive review changed across verification range"
            )
        try:
            review = json.loads(review_before)
        except json.JSONDecodeError as exc:
            raise ValueError("invalid trusted-base durable archive review JSON") from exc
        if review.get("status") != required_status:
            raise ValueError("durable archive review status mismatch")
        plan = review.get("durable_evidence_plan")
        if not isinstance(plan, dict) or plan.get("root") != root:
            raise ValueError("durable archive review/root mismatch")

        boundary = manifest.get("authority_boundary")
        if (
            not isinstance(boundary, dict)
            or boundary.get("archive_copy_only") is not True
            or any(
                value is not False
                for key, value in boundary.items()
                if key != "archive_copy_only"
            )
        ):
            raise ValueError("invalid trusted-base durable archive authority")

        invariants = manifest.get("invariants")
        if (
            not isinstance(invariants, dict)
            or invariants.get("decision") != review.get("decision")
            or invariants.get("terminal_candidate") is not False
        ):
            raise ValueError("durable archive decision identity mismatch")

        expected: dict[str, str] = {}
        archive_names: set[str] = set()
        groups = (
            manifest.get("source_partition_artifact"),
            manifest.get("same_partition_resume_artifact"),
        )
        for group in groups:
            if not isinstance(group, dict):
                raise ValueError("durable archive artifact identity missing")
            run_id = group.get("run_id")
            artifact_id = group.get("artifact_id")
            digest = group.get("artifact_digest")
            members = group.get("members")
            if (
                type(run_id) is not int
                or run_id <= 0
                or type(artifact_id) is not int
                or artifact_id <= 0
                or not isinstance(digest, str)
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
                or not isinstance(members, list)
                or not members
            ):
                raise ValueError("invalid durable archive artifact identity")
            for item in members:
                if not isinstance(item, dict) or set(item) != {
                    "source_path", "archive_name", "bytes", "sha256"
                }:
                    raise ValueError("invalid durable archive member schema")
                source_path = item["source_path"]
                archive_name = item["archive_name"]
                size = item["bytes"]
                digest = item["sha256"]
                if (
                    not isinstance(source_path, str)
                    or not source_path
                    or source_path.startswith("/")
                    or ".." in Path(source_path).parts
                    or not isinstance(archive_name, str)
                    or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", archive_name)
                    or archive_name in archive_names
                    or type(size) is not int
                    or size <= 0
                    or not isinstance(digest, str)
                    or not re.fullmatch(r"[0-9a-f]{64}", digest)
                ):
                    raise ValueError("invalid durable archive member identity")
                archive_names.add(archive_name)
                expected[root + "/" + archive_name] = digest

        if set(plan.get("source_partition_members", [])) | set(
            plan.get("resume_members", [])
        ) != archive_names:
            raise ValueError("durable archive review/member set mismatch")
        matches.append((manifest_path, expected))

    if len(matches) > 1:
        raise ValueError("multiple trusted-base durable archive registrations for archive root")
    return matches[0][1] if matches else None


def verified_archive_paths(base: str, head: str, paths: list[str]) -> set[str]:
    """Admit append-only research receipts only from registrations trusted on base."""
    evidence_prefix = "validation/research/evidence/"
    evidence_paths = [path for path in paths if path.startswith(evidence_prefix)]
    if not evidence_paths:
        return set()

    roots = sorted({
        path.rsplit("/", 1)[0]
        for path in evidence_paths
        if "/" in path[len(evidence_prefix):]
    })
    verified: set[str] = set()
    for root in roots:
        expected = _i015_archive_registration(base, head, root)
        if expected is None:
            expected = _terminal_research_archive_registration(base, head, root)
        if expected is None:
            expected = _durable_research_archive_registration(base, head, root)
        if expected is None:
            continue
        verified.update(_verify_append_only_archive(base, head, paths, expected))
    return verified


def enforce_release_version(base: str, head: str, paths: list[str]) -> None:
    verified_receipts = verified_archive_paths(base, head, paths)
    release_paths = [path for path in paths
                     if not is_release_neutral(path) and path not in verified_receipts]
    if not release_paths:
        return
    base_version = project_version(base)
    head_version = project_version(head)
    if parse_semver(head_version) <= parse_semver(base_version):
        raise ValueError(
            "release-bearing change must advance SemVer: "
            f"base={base_version} head={head_version} paths={release_paths[:8]}"
        )
    change_version = changelog_version(head)
    if change_version != head_version:
        raise ValueError(
            f"release version drift: CMake={head_version} CHANGELOG={change_version}"
        )


def analyze(paths: list[str], force_full: bool = False, cmake_version_only_change: bool = False) -> dict:
    if force_full:
        paths = paths or ["<forced-main-full>"]
    if not paths:
        return _full("empty diff conservatively expands to full", [])
    effective_paths = [
        path for path in paths
        if not (cmake_version_only_change and path == 'CMakeLists.txt')
    ]
    registry_metadata_only = (
        not force_full
        and effective_paths
        and any(p in RESEARCH_REGISTRY_METADATA_FILES for p in effective_paths)
        and all(is_docs(p) or p in RESEARCH_REGISTRY_METADATA_FILES for p in effective_paths)
    )
    if registry_metadata_only:
        reason = (
            "research registry metadata-only change"
            if all(p in RESEARCH_REGISTRY_METADATA_FILES for p in effective_paths)
            else "research registry lifecycle metadata-only change"
        )
        return _fast_only(reason, paths)
    if (
        not force_full
        and effective_paths
        and all(p in PROGRAM_ARCHIVE_GOVERNANCE_FILES for p in effective_paths)
    ):
        return _governance_only("program archive governance-only change", paths)
    if not force_full and all(is_docs(p) for p in effective_paths):
        reason = (
            'version-only release metadata'
            if cmake_version_only_change and not effective_paths
            else 'documentation-only change'
        )
        return _fast_only(reason, paths)
    if force_full:
        return _full("main push / explicit full verification", paths)
    # Canonical research authority or downstream metric edits may change
    # eligibility/scoring even when they do not affect SDK or SemVer.
    # Keep FULL verification; unknown validation tools are not exempt.
    if any(p in ("validation/research-authority.json", "validation/tools/authority.py",
                 "validation/tools/downstream_metrics.py",
                 "validation/tools/build_aec_research_corpus.py",
                 "validation/tools/build_hosted_aec_corpus.py",
                 "validation/hosted_aec.datasets.lock.json",
                 "validation/policies/validation-hosted-aec-smoke.json",
                 "validation/tools/tuning_iteration.py",
                 "validation/tools/tuning_iteration_engine.py",
                 "validation/tools/tuning_replay.py")
           for p in effective_paths):
        return _full("canonical research validation authority requires full checks",
                     paths, run_tuning=requires_tuning_search(paths))

    flags = {
        "aec": False, "ns": False, "resampler": False, "activity": False,
        "runtime": False, "validation": False, "certification": False,
        "bench": False, "alsa": False, "public": False, "unknown": False,
    }
    for p in effective_paths:
        if p.startswith(".github/") or p == "CMakeLists.txt" or p.startswith("cmake/"):
            flags["unknown"] = True
        elif p.startswith("include/"):
            flags["public"] = True
        elif p.startswith("tests/") or p.startswith("fuzz/"):
            flags["unknown"] = True
        elif p.startswith("src/platform/") or p.startswith("include/audio_pipeline/audio_runtime"):
            flags["runtime"] = True
        elif "aec" in p and (p.startswith("src/") or p.startswith("include/")):
            flags["aec"] = True
        elif ("ns" in p or "noise" in p) and (p.startswith("src/") or p.startswith("include/")):
            flags["ns"] = True
        elif "resampl" in p and (p.startswith("src/") or p.startswith("include/")):
            flags["resampler"] = True
        elif ("vad" in p or "activity" in p) and (p.startswith("src/") or p.startswith("include/")):
            flags["activity"] = True
        elif p.startswith("src/"):
            flags["unknown"] = True
        elif p.startswith("validation/") or p.startswith("eval/"):
            flags["validation"] = True
        elif p in HISTORICAL_CERTIFICATION_ONLY:
            # Retired product approval code must always receive full CI when
            # deleted or when a historical replay guard changes.
            flags["unknown"] = True
        elif p.startswith("certification/") or p == "tools/target_evidence.py":
            flags["certification"] = True
        elif p.startswith("bench/") or p.startswith("scripts/compare-"):
            flags["bench"] = True
        elif p.startswith("examples/alsa"):
            flags["alsa"] = True
        elif p == "examples/process_pcm.c":
            # This executable is the canonical acoustic replay boundary.
            # Keep its existing C/performance coverage and also run audio
            # validation when the CLI is the only behavioral change.
            flags["bench"] = True
            flags["validation"] = True
        elif p == "tools/acoustic_upgrade_decision.py":
            flags["unknown"] = True
        elif p in ACOUSTIC_RESEARCH_FILES or p in (
                "tools/runner_preflight.py", "tools/codex_assets/dualmic_stages_build.py"):
            # Research source-bound readiness and isolated observer builds are
            # release-neutral; their source/ABI decisions require full CI.
            flags["unknown"] = True
        elif p.startswith("examples/") or p.startswith("tools/"):
            flags["bench"] = True
        elif p.startswith("scripts/") or p.startswith("ci/") or p.startswith("hil/"):
            flags["unknown"] = True
        elif not is_docs(p):
            flags["unknown"] = True

    if flags["unknown"] or flags["public"]:
        return _full(
            "core/public/build/unknown change",
            paths,
            run_tuning=requires_tuning_search(paths),
        )

    dsp = flags["aec"] or flags["ns"] or flags["resampler"] or flags["activity"]
    code = dsp or flags["runtime"] or flags["bench"] or flags["alsa"]
    python_only = (flags["validation"] or flags["certification"]) and not code
    comps = {"composition-full", "composition-low", "composition-tiny"}
    if flags["aec"]:
        comps.add("composition-aec-only")
    if flags["ns"]:
        comps.add("composition-ns-only")
    if flags["resampler"]:
        comps.add("composition-fast-resampler")
    if flags["activity"]:
        comps.add("composition-activity-only")
    compositions = sorted(c for c in comps if c != "composition-full") if dsp else []
    return {
        "docs_only": False,
        "full": False,
        "run_ci": code,
        "run_quality": dsp or flags["runtime"],
        "run_audio": dsp or flags["validation"] or flags["certification"],
        "run_tuning": requires_tuning_search(paths),
        "run_resource": dsp or flags["runtime"],
        "run_codeql": code,
        "run_perf": dsp or flags["bench"],
        "run_alsa": flags["alsa"] or flags["runtime"],
        "run_aec_backend": flags["aec"],
        "run_ns_backend": flags["ns"],
        "run_extended": dsp or flags["runtime"],
        "run_abi": flags["runtime"],
        "run_lab": False,
        "compositions": compositions,
        "arm": DSP_ARM if dsp or flags["runtime"] else [],
        "reason": "validation/certification-only" if python_only else "targeted component change",
        "paths": paths,
    }


def _governance_only(reason: str, paths: list[str]) -> dict:
    return {
        "docs_only": False,
        "full": False,
        "run_ci": False,
        "run_quality": False,
        "run_audio": False,
        "run_tuning": False,
        "run_resource": False,
        "run_codeql": False,
        "run_perf": False,
        "run_alsa": False,
        "run_aec_backend": False,
        "run_ns_backend": False,
        "run_extended": False,
        "run_abi": False,
        "run_lab": False,
        "compositions": [],
        "arm": [],
        "reason": reason,
        "paths": paths,
    }


def _fast_only(reason: str, paths: list[str]) -> dict:
    return {
        "docs_only": True,
        "full": False,
        "run_ci": False,
        "run_quality": False,
        "run_audio": False,
        "run_tuning": False,
        "run_resource": False,
        "run_codeql": False,
        "run_perf": False,
        "run_alsa": False,
        "run_aec_backend": False,
        "run_ns_backend": False,
        "run_extended": False,
        "run_abi": False,
        "run_lab": False,
        "compositions": [],
        "arm": [],
        "reason": reason,
        "paths": paths,
    }


def _full(reason: str, paths: list[str], *, run_tuning: bool = True) -> dict:
    return {
        "docs_only": False,
        "full": True,
        "run_ci": True,
        "run_quality": True,
        "run_audio": True,
        "run_tuning": run_tuning,
        "run_resource": True,
        "run_codeql": True,
        "run_perf": True,
        "run_alsa": True,
        "run_aec_backend": True,
        "run_ns_backend": True,
        "run_extended": True,
        "run_abi": True,
        "run_lab": True,
        "compositions": FULL_COMPOSITIONS,
        "arm": FULL_ARM,
        "reason": reason,
        "paths": paths,
    }


def emit(result: dict, github_output: Path | None) -> None:
    print(json.dumps(result, sort_keys=True))
    if github_output:
        scalar = {k: v for k, v in result.items() if k not in {"paths", "compositions", "arm"}}
        with github_output.open("a", encoding="utf-8") as handle:
            for key, value in scalar.items():
                if isinstance(value, bool):
                    value = str(value).lower()
                handle.write(f"{key}={value}\n")
            handle.write("composition_matrix=" + json.dumps(result["compositions"], separators=(",", ":")) + "\n")
            handle.write("arm_matrix=" + json.dumps(result["arm"], separators=(",", ":")) + "\n")


def self_test() -> None:
    assert "D" in DIFF_FILTER, "deleted paths must participate in CI impact analysis"
    assert analyze(["README.md"])["docs_only"]
    registry_metadata = analyze([
        ".github/research/evidence-index.json",
        "docs/REPOSITORY_LIFECYCLE.md",
        "docs/REPOSITORY_LIFECYCLE.zh-CN.md",
    ])
    assert registry_metadata["docs_only"] and not registry_metadata["full"]
    assert registry_metadata["reason"] == "research registry lifecycle metadata-only change"
    registry_alone = analyze([".github/research/evidence-index.json"])
    assert registry_alone["reason"] == "research registry metadata-only change"
    assert analyze([".github/research/evidence-index.json", "scripts/research_registry.py"])["full"]
    assert analyze(["scripts/research_registry.py"])["full"]
    assert analyze([".github/research/evidence-index.json", "scripts/unreviewed_registry_tool.py"])["full"]
    assert is_release_neutral(".github/workflows/verify.yml")
    assert is_release_neutral("ci/Dockerfile")
    assert is_release_neutral("tests/test_pipeline.c")
    assert is_release_neutral("fuzz/fuzz_pipeline.c")
    for historical in sorted(HISTORICAL_CERTIFICATION_ONLY):
        assert is_release_neutral(historical), historical
        assert analyze([historical])["full"], historical
    assert not is_release_neutral("tools/unknown_product_approval.py")
    assert is_release_neutral("scripts/ci_impact.py")
    assert is_release_neutral("scripts/docs_consistency.py")
    assert is_release_neutral("scripts/github_governance.py")
    assert is_release_neutral("scripts/run_archived_governance_tests.py")
    assert is_release_neutral("scripts/bootstrap_github_governance.py")
    assert is_release_neutral("scripts/research_github_governance.py")
    restore = analyze(["scripts/bootstrap_github_governance.py"])
    assert restore["full"] and restore["run_lab"]
    assert is_release_neutral("scripts/public_surface_contract.py")
    assert is_release_neutral("scripts/check-abi-contract.sh")
    assert is_release_neutral("scripts/check-architecture.sh")
    for path in ("lab/data-sources.lock.json", "lab/scripts/researchctl.py",
                 "validation/extended.datasets.lock.json",
                 "validation/hosted_real.datasets.lock.json",
                 "validation/tools/build_hosted_real_corpus.py",
                 "validation/tools/extended_dataset_lock.py",
                 "validation/tools/prepare_extended_validation.py",
                 "validation/tools/build_extended_real_corpus.py"):
        assert is_release_neutral(path), path
    for path in ("validation/tools/build_hosted_aec_corpus.py",
                 "validation/hosted_aec.datasets.lock.json",
                 "validation/policies/validation-hosted-aec-smoke.json"):
        assert is_release_neutral(path), path
        classified = analyze([path])
        assert classified["full"] and classified["run_audio"], path
        mixed = analyze([path, "docs/README.zh-CN.md"])
        assert mixed["full"] and mixed["run_audio"], path
    builder = "validation/tools/build_aec_research_corpus.py"
    assert is_release_neutral(builder)
    selection = analyze([builder])
    assert selection["full"] and selection["run_audio"] and selection["run_extended"]
    assert not is_release_neutral("validation/tools/build_aec_research_corpus_unreviewed.py")
    assert not is_release_neutral("validation/tools/subdir/build_aec_research_corpus.py")
    from unittest.mock import patch
    with patch(__name__ + ".project_version", return_value="2.3.65"):
        enforce_release_version("base", "head", [builder])
        try:
            enforce_release_version("base", "head", [builder, "src/aec/ap_aec_mdf.c"])
        except ValueError as error:
            assert "must advance SemVer" in str(error)
        else:
            raise AssertionError("research builder exempted production version changes")
    for admission in ("validation/tools/tuning_iteration.py",
                      "validation/tools/tuning_iteration_engine.py",
                      "validation/tools/tuning_replay.py"):
        assert is_release_neutral(admission)
        classified = analyze([admission])
        assert classified["full"] and classified["run_audio"] and classified["run_extended"]
        assert not is_release_neutral(admission.replace(".py", "_unreviewed.py"))
        with patch(__name__ + ".project_version", return_value="2.3.65"):
            try:
                enforce_release_version("base", "head", [admission, "src/aec/ap_aec_mdf.c"])
            except ValueError as error:
                assert "must advance SemVer" in str(error)
            else:
                raise AssertionError("optimizer admission exempted production changes")
    assert not is_release_neutral("validation/tools/unregistered_source_adapter.py")
    assert is_release_neutral("scripts/program.py")
    assert is_release_neutral("scripts/test_history.py")
    assert is_release_neutral("scripts/compare-runtime-perf.sh")
    assert is_release_neutral("scripts/verify-shipping-toolchain.sh")
    assert is_release_neutral("scripts/verify-research-toolchain.sh")
    assert is_release_neutral("scripts/verify-release-source.sh")
    assert is_release_neutral("scripts/verify-research-source.sh")
    assert not is_release_neutral("scripts/verify-unreviewed-source.sh")
    integrity = analyze(["scripts/verify-release-source.sh",
                         "scripts/verify-research-source.sh",
                         "tests/test_release_source.py", "tests/test_research_source.py"])
    assert integrity["full"] and not integrity["docs_only"]
    assert is_release_neutral("validation/research-authority.json")
    assert is_release_neutral("validation/tools/authority.py")
    assert is_release_neutral("validation/tools/downstream_metrics.py")
    assert not is_release_neutral("validation/tools/authority_unknown.py")
    research_authority = analyze(["validation/research-authority.json", "validation/tools/authority.py"])
    assert research_authority["full"] and not research_authority["docs_only"]
    for path in ("validation/research-authority.json", "validation/tools/authority.py",
                 "validation/tools/downstream_metrics.py"):
        observed = analyze([path])
        assert observed["full"] and observed["run_extended"] and observed["run_audio"], path
    assert not is_release_neutral("scripts/verify-unreviewed-toolchain.sh")
    retired_lab = [
        "lab/ansible/inventory.example.yml",
        "lab/ansible/site.yml",
        "lab/scripts/labctl.py",
        "lab/ansible/roles/audio_builder/tasks/main.yml",
        "lab/ansible/roles/certification_archive/tasks/main.yml",
    ]
    assert all(is_release_neutral(path) for path in retired_lab)
    assert analyze(retired_lab)["full"] and not analyze(retired_lab)["docs_only"]
    for unknown in ("lab/ansible/roles/unreviewed_product/tasks/main.yml",
                    "lab/scripts/unreviewed_shipping.py",
                    "src/platform/shipping_controller.c"):
        assert not is_release_neutral(unknown), unknown
    tool = analyze(["scripts/verify-shipping-toolchain.sh",
                    "scripts/verify-research-toolchain.sh"])
    assert tool["full"] and not tool["docs_only"]
    assert is_release_neutral("tools/acoustic_upgrade_decision.py")
    assert not is_release_neutral("tools/unreviewed_acoustic_upgrade.py")
    acoustic = analyze(["tools/acoustic_upgrade_decision.py"])
    assert acoustic["full"] and not acoustic["docs_only"] and acoustic["run_lab"]
    assert is_release_neutral("tools/runner_preflight.py")
    assert not is_release_neutral("tools/runner_preflight_unreviewed.py")
    runner = analyze(["tools/runner_preflight.py"])
    assert runner["full"] and not runner["docs_only"]
    for path in sorted(DEVICE_RESEARCH_FILES):
        assert is_release_neutral(path)
    for path in sorted(ACOUSTIC_RESEARCH_FILES):
        assert is_release_neutral(path), path
        impact = analyze([path])
        assert impact["full"] and not impact["docs_only"], path
    for path in ("research/acoustic_lab/src/unregistered.c",
                 "tools/codex_assets/acoustic_lab/unregistered.py",
                 "tools/codex_assets/f10_unregistered.py",
                 "research/experiments/other.json", "CMakeLists.txt",
                 "include/acoustic_guard.h", "src/echo/echo.c"):
        assert not is_release_neutral(path), path
    assert not is_release_neutral("tools/codex_assets/unregistered_backend.py")
    assert not is_release_neutral("tools/codex_assets/dualmic_stages_build_unregistered.py")
    dualmic_observer = analyze(["tools/codex_assets/dualmic_stages_build.py"])
    assert dualmic_observer["full"] and not dualmic_observer["docs_only"]
    assert is_release_neutral("docs/program/plan.json")
    assert is_release_neutral("docs/program/iterations/I001.json")
    assert not is_release_neutral("scripts/unregistered-program.py")
    assert not is_release_neutral("validation/tools/build_aec_motion_corpus.py")
    for path in [
        "scripts/program.py", "scripts/public_surface_contract.py",
        "scripts/check-abi-contract.sh", "docs/program/plan.json",
        "docs/program/iterations/I001.json",
    ]:
        program = analyze([path])
        assert program["full"] and program["run_lab"] and not program["docs_only"]
    assert is_release_neutral("validation/tools/build_agc_tuning_corpus.py")
    assert is_release_neutral("validation/tools/build_ns_tuning_corpus.py")
    assert is_release_neutral("validation/policies/validation-agc-stage-tuning.json")
    assert is_release_neutral("validation/policies/validation-ns-stage-tuning.json")
    assert is_release_neutral("validation/tuning/search-spaces/agc-stage-v1.json")
    for path in sorted(RELEASE_NEUTRAL_VALIDATION_FILES):
        assert is_release_neutral(path), path
    assert not is_release_neutral("validation/failure-replay/observed-failure.json")
    assert not is_release_neutral("validation/authority.json")
    assert not is_release_neutral("validation/tools/run_validation.py")
    assert not is_release_neutral("validation/tools/stage_profile_support.py")
    assert is_release_neutral("validation/failure-replay/catalog.json")
    assert is_release_neutral("validation/failure-replay/entries/s003-capture-clipping-v1.json")
    assert not is_release_neutral("validation/policies/validation-smoke.json")
    assert not is_release_neutral("lab/requirements-ansible.txt")
    assert not is_release_neutral("src/core/ap_pipeline.c")
    assert parse_semver("2.3.1") > parse_semver("2.3.0")
    ns = analyze(["src/modules/ap_ns_module.c"])
    assert ns["run_ns_backend"] and ns["run_tuning"] and not ns["full"] and "composition-ns-only" in ns["compositions"]
    aec = analyze(["src/modules/ap_aec_module.c"])
    assert aec["run_aec_backend"] and aec["run_tuning"] and "composition-aec-only" in aec["compositions"]
    val = analyze(["validation/tools/run_validation.py"])
    assert val["run_audio"] and val["run_tuning"] and not val["run_ci"] and val["arm"] == [] and not val["run_lab"]
    for pcm_paths, version_only_change in (
        (["examples/process_pcm.c"], False),
        (["CMakeLists.txt", "examples/process_pcm.c"], True),
    ):
        pcm = analyze(pcm_paths, cmake_version_only_change=version_only_change)
        assert pcm["run_audio"] and pcm["run_ci"] and pcm["run_codeql"] and pcm["run_perf"]
        assert not pcm["full"] and not pcm["docs_only"]
    assert not analyze(["examples/build_info.c"])["run_audio"]
    tuning_val = analyze([
        "validation/tools/build_agc_tuning_corpus.py",
        "validation/policies/validation-agc-stage-tuning.json",
        "validation/tuning/search-spaces/agc-stage-v1.json",
    ])
    assert tuning_val["run_audio"] and tuning_val["run_tuning"] and not tuning_val["run_ci"] and not tuning_val["full"]
    versioned_val = analyze(
        ["CMakeLists.txt", "validation/tools/run_validation.py"],
        cmake_version_only_change=True,
    )
    assert versioned_val["run_audio"] and not versioned_val["full"]
    version_only = analyze(["CMakeLists.txt"], cmake_version_only_change=True)
    assert version_only["docs_only"] and not version_only["full"]
    registry_only = analyze([".github/research/evidence-index.json"])
    assert registry_only["docs_only"] and not registry_only["full"]
    assert registry_only["reason"] == "research registry metadata-only change"
    registry_mixed = analyze([
        ".github/research/evidence-index.json",
        "validation/tools/run_validation.py",
    ])
    assert registry_mixed["full"] and registry_mixed["run_lab"]
    registry_main = analyze([".github/research/evidence-index.json"], True)
    assert registry_main["full"] and registry_main["run_lab"]
    governance = analyze(sorted(PROGRAM_ARCHIVE_GOVERNANCE_FILES))
    assert not governance["docs_only"] and not governance["full"]
    assert governance["reason"] == "program archive governance-only change"
    for key in (
        "run_ci", "run_quality", "run_audio", "run_tuning", "run_resource", "run_codeql",
        "run_perf", "run_alsa", "run_aec_backend", "run_ns_backend",
        "run_extended", "run_abi", "run_lab",
    ):
        assert governance[key] is False, (key, governance[key])
    assert governance["compositions"] == [] and governance["arm"] == []
    governance_main = analyze(sorted(PROGRAM_ARCHIVE_GOVERNANCE_FILES), True)
    assert governance_main["full"] and governance_main["run_lab"]
    governance_mixed = analyze([
        ".github/program/terminal_workflow_retirement.py",
        "src/core/ap_pipeline.c",
    ])
    assert governance_mixed["full"] and governance_mixed["run_lab"]
    governance_with_deleted_workflow = analyze([
        ".github/program/terminal_workflow_retirement.py",
        ".github/workflows/research-stage-lane-optimization.yml",
    ])
    assert governance_with_deleted_workflow["full"] and governance_with_deleted_workflow["run_lab"]
    promotion_governance = analyze([".github/program/promotion_governance.py"])
    assert promotion_governance["full"] and promotion_governance["run_lab"]
    assert not promotion_governance["run_tuning"]
    unknown = analyze(["scripts/new-thing.sh"])
    assert unknown["full"] and unknown["run_lab"] and not unknown["run_tuning"]
    assert len(unknown["arm"]) == len(FULL_ARM)
    lab = analyze(["lab/ansible/site.yml"])
    assert lab["full"] and lab["run_lab"] and not lab["run_tuning"]
    lab_workflow = analyze([".github/workflows/lab-user-mode.yml"])
    assert lab_workflow["full"] and lab_workflow["run_lab"] and not lab_workflow["run_tuning"]
    hil = analyze(["hil/board.schema.json"])
    assert hil["full"] and hil["run_lab"] and not hil["run_tuning"]
    certification = analyze(["certification/record.schema.json"])
    assert certification["run_audio"] and not certification["run_tuning"]
    audio_workflow = analyze([".github/workflows/audio-quality-gates.yml"])
    assert audio_workflow["full"] and audio_workflow["run_tuning"]
    verify_workflow = analyze([".github/workflows/verify.yml"])
    assert verify_workflow["full"] and verify_workflow["run_tuning"]
    impact_self = analyze(["scripts/ci_impact.py"])
    assert impact_self["full"] and impact_self["run_tuning"]
    forced = analyze([], True)
    assert forced["full"] and forced["run_lab"] and forced["run_tuning"]
    subprocess.run(
        ["python3", str(ROOT / "tests/validation/test_ci_archive_receipts.py")], check=True
    )
    print("ci impact analyzer self-test: OK")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--force-full", action="store_true")
    parser.add_argument("--github-output", type=Path)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args()
    validate_maintenance_workflow_contract()
    if args.self_test:
        self_test()
        return 0
    paths = args.paths
    if not paths:
        if not args.base or not args.head:
            parser.error("provide paths or --base/--head")
        paths = changed_files(args.base, args.head)
    if args.base and args.head:
        enforce_release_version(args.base, args.head, paths)
    cmake_only = bool(
        args.base and args.head and 'CMakeLists.txt' in paths
        and cmake_version_only(args.base, args.head)
    )
    emit(analyze(paths, args.force_full, cmake_only), args.github_output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

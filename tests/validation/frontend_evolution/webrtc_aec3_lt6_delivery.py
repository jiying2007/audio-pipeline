#!/usr/bin/env python3
"""Exact LT6 synthetic observability recovery delivery; never an acoustic gate.

The historical custody gap is mandatory. This gate verifies immutable results,
not a rerun of the observer or any restoration algorithm.
"""
from __future__ import annotations
import json
import math
from pathlib import Path
import subprocess
import sys

from webrtc_aec3_lt5_delivery import digest, git_blob, load

BASE = "516391e255f18ffd4700c05d610ef2d6059cec57"
METHOD = "9eb3b67ddbb1fe1ce61e8b41d00ae796f4d8da4f"
PUBLICATION = "af2450036cccea605d81e8f0abe30f5140230112"
REGISTRY = ".github/research/evidence-index.json"
SCOPE = "tests/validation/frontend_evolution/webrtc_aec3_selection_scope.py"
TEST = "tests/validation/frontend_evolution/test_webrtc_aec3_selection_scope.py"
HELPER = "tests/validation/frontend_evolution/webrtc_aec3_lt6_delivery.py"
DIRECTORY = "docs/research/frontend-evolution-v1/LT6_RENDER_SUBSPACE_OBSERVABILITY_20261201/"
PLAN = ".github/research/frontend-evolution-v1/lt6-render-subspace-observability-v1.json"
MODIFIED = frozenset((REGISTRY, SCOPE, TEST))
AFTER_BLOBS = {
    ".github/research/frontend-evolution-v1/lt6-render-subspace-observability-v1.json": "e793196b35ca21379ee0246811424e42a677d53f",
    "docs/research/frontend-evolution-v1/LT6_RENDER_SUBSPACE_OBSERVABILITY_20261201/README.zh-CN.md": "7c1dcc5794c65043668debec96b152e4b2641a74",
    "docs/research/frontend-evolution-v1/LT6_RENDER_SUBSPACE_OBSERVABILITY_20261201/archive-readback.json": "6526369f900d2e781ac6905d9edd972bed0892be",
    "docs/research/frontend-evolution-v1/LT6_RENDER_SUBSPACE_OBSERVABILITY_20261201/execution.json": "dd1377238824eb561abceaaa3bc617bc37fde316",
    "docs/research/frontend-evolution-v1/LT6_RENDER_SUBSPACE_OBSERVABILITY_20261201/independent-readback.json": "2bc2b3e0593cbad6e090a8eff174d929526abb1c",
    "docs/research/frontend-evolution-v1/LT6_RENDER_SUBSPACE_OBSERVABILITY_20261201/result.json": "eddf79fdfab42b2bc20526f7cc89d4e6a8b70334",
    "tests/validation/frontend_evolution/lt6_independent_readback.py": "8648d727f2756bb463dc98b793d0aeaf146e5c66",
    "tests/validation/frontend_evolution/lt6_render_subspace_observer.py": "70469ec2314fd1bd0e966f134027b3040dd914d0",
    ".github/research/evidence-index.json": "57839afaae35872d4b28a1ac2e816e89dc0a1057",
    "tests/validation/frontend_evolution/webrtc_aec3_selection_scope.py": "fac5a726756edda629f50907f4979a7988dd1c05",
    "tests/validation/frontend_evolution/test_webrtc_aec3_selection_scope.py": "0f602633346ce5371778c318c988ce7c4202cec8"
}
NEW_PATHS = (frozenset(AFTER_BLOBS) - MODIFIED) | {HELPER}
PATHS = NEW_PATHS | MODIFIED
RECORDS = json.loads(r'''[
  {
    "branch": "research/lt6-render-subspace-observability-20261130",
    "head_sha": "9eb3b67ddbb1fe1ce61e8b41d00ae796f4d8da4f",
    "status": "ACCEPTED",
    "evidence": [
      "issue:992",
      "parent-issue:657:active",
      "method-freeze:9eb3b67ddbb1fe1ce61e8b41d00ae796f4d8da4f",
      "observer-sha256:20b193c9e345b6d3f36350c3b2de481f5620c1f85d2690ec90293602cecf8534",
      "reader-sha256:428e0523697d42bce2ebda971c59e4bd5b13259e4a62abd366a7c0365fe5a47a",
      "decision:retain-method-and-original-custody-gap;no-GC-or-promotion"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt6-observability-reproduction-20261201",
    "head_sha": "af2450036cccea605d81e8f0abe30f5140230112",
    "status": "ACCEPTED",
    "evidence": [
      "issue:992",
      "parent-issue:657:active",
      "method-freeze:9eb3b67ddbb1fe1ce61e8b41d00ae796f4d8da4f",
      "result-publication:af2450036cccea605d81e8f0abe30f5140230112",
      "recovery-custody:NEW_REPRODUCTION_NOT_ORIGINAL",
      "result-sha256:9250659f0cf695cf73251c63937840628c15563f5a6fa05bc983b13746d36a1c",
      "independent-readback-sha256:9ec47781380c45bf6e74cd26a6b917c167d6609e8c492e7604e2597f7789f907",
      "archive-sha256:9e750e5b3ff81ff54ca7a44b34ded6d50e1d3ca89546bd0291ff151a6c7e5441",
      "decision:OBSERVABILITY_LIMIT_WITNESS_ONLY_NO_RESTORATION_NO_PROMOTION;no-GC"
    ],
    "gc_eligible": false,
    "auto_gc": false
  }
]''')
RESULT = "9250659f0cf695cf73251c63937840628c15563f5a6fa05bc983b13746d36a1c"
READBACK = "9ec47781380c45bf6e74cd26a6b917c167d6609e8c492e7604e2597f7789f907"
ARCHIVE = "9e750e5b3ff81ff54ca7a44b34ded6d50e1d3ca89546bd0291ff151a6c7e5441"
OBSERVER = "20b193c9e345b6d3f36350c3b2de481f5620c1f85d2690ec90293602cecf8534"
READER = "428e0523697d42bce2ebda971c59e4bd5b13259e4a62abd366a7c0365fe5a47a"
IDS = ("modeled_far", "common_near", "unmodeled_far", "coherent_near_alias",
       "differential_near", "silent_render", "rank_deficient")
DECISION = "OBSERVABILITY_LIMIT_WITNESS_ONLY_NO_RESTORATION_NO_PROMOTION"
CUSTODY = "NEW_REPRODUCTION_NOT_ORIGINAL"


def need(ok, reason):
    if not ok:
        raise ValueError("LT6_DELIVERY_" + reason)


def expected_registry(git_bytes):
    frozen = git_bytes(BASE, REGISTRY)
    obj = json.loads(frozen)
    need(len(obj["records"]) == 97, "REGISTRY_BASE_CARDINALITY")
    need(not ({x["branch"] for x in obj["records"]} & {x["branch"] for x in RECORDS}),
         "REGISTRY_DUPLICATE")
    suffix = b"\n  ]\n}\n"
    need(frozen.endswith(suffix), "REGISTRY_LAYOUT")
    addition = ",\n".join("\n".join("    " + line for line in
        json.dumps(row, indent=2, ensure_ascii=False).splitlines()) for row in RECORDS).encode()
    expected = frozen[:-len(suffix)] + b",\n" + addition + suffix
    obj["records"].extend(RECORDS)
    need(json.loads(expected) == obj, "REGISTRY_HISTORY_CHANGED")
    return expected


def historical_registry_view(data, git_bytes):
    if not any(row["branch"].encode() in data for row in RECORDS):
        return data
    need(data == expected_registry(git_bytes), "REGISTRY_UNKNOWN_OR_MUTATED")
    return git_bytes(BASE, REGISTRY)


def historical_view(path, data, git_bytes):
    if path == REGISTRY:
        return historical_registry_view(data, git_bytes)
    if path in (SCOPE, TEST):
        frozen = git_bytes(BASE, path)
        if data == frozen:
            return data
        need(git_blob(data) == AFTER_BLOBS[path], "HISTORICAL_ADAPTER_CHANGED:" + path)
        return frozen
    return data


def result_path(path):
    return path.startswith(DIRECTORY)


def claims(changes):
    if any(path in NEW_PATHS or result_path(path) for path in changes):
        return True
    return REGISTRY in changes and any(row["branch"].encode() in v
        for row in RECORDS for v in changes[REGISTRY] if v is not None)


def validate_new_addition(path, before, after, root):
    need(path in NEW_PATHS and before is None and type(after) is bytes, "PUBLISHED_REWRITE:" + path)
    if path in AFTER_BLOBS:
        need(git_blob(after) == AFTER_BLOBS[path], "REGISTERED_BLOB_MISMATCH:" + path)
    else:
        need(path == HELPER and after == (root / HELPER).read_bytes()
             and b"def validate_transition(" in after and b"def qualify(" in after, "HELPER_IDENTITY")


def validate_transition(changes, git_bytes, root):
    need(set(changes) == PATHS, "EXACT_PATH_SET_REQUIRED")
    for path, (before, after) in changes.items():
        need(type(after) is bytes and after == (root / path).read_bytes(), "WORKTREE_OR_DELETION:" + path)
        if path in MODIFIED:
            need(before == git_bytes(BASE, path), "UNREGISTERED_PREDECESSOR:" + path)
            need(git_blob(after) == AFTER_BLOBS[path], "REGISTERED_BLOB_MISMATCH:" + path)
        else:
            validate_new_addition(path, before, after, root)
    need(changes[REGISTRY][1] == expected_registry(git_bytes), "CUSTODY_APPEND_CHANGED")


def close(a, b, tol=1e-12):
    return math.isfinite(a) and math.isfinite(b) and math.isclose(a, b, rel_tol=tol, abs_tol=tol)


def validate_results(root):
    p = load(root, PLAN)
    result = load(root, DIRECTORY + "result.json")
    independent = load(root, DIRECTORY + "independent-readback.json")
    execution = load(root, DIRECTORY + "execution.json")
    archive = load(root, DIRECTORY + "archive-readback.json")
    need(digest((root / (DIRECTORY + "result.json")).read_bytes()) == RESULT
         and digest((root / (DIRECTORY + "independent-readback.json")).read_bytes()) == READBACK,
         "EXACT_RESULT_READBACK_IDENTITY")
    expected_sources = {
        "tests/validation/frontend_evolution/lt6_render_subspace_observer.py": OBSERVER,
        "tests/validation/frontend_evolution/lt6_independent_readback.py": READER}
    need({x["path"]: x["sha256"] for x in p["sources"]} == expected_sources,
         "METHOD_SOURCE_INVENTORY")
    for row in p["sources"]:
        raw = (root / row["path"]).read_bytes()
        need(digest(raw) == row["sha256"] and git_blob(raw) == row["git_blob"], "METHOD_SOURCE_IDENTITY")
    need(p["experiment_id"] == "LT6-CAUSAL-RENDER-SUBSPACE-OBSERVABILITY-V1"
         and p["issue"] == 992 and p["previous_delivery"] == 991
         and p["rate_hz"] == 16000 and p["frame_samples"] == 160
         and p["render_lags"] == list(range(0, 225, 32)) and p["pivot_relative"] == 1e-12
         and p["decision"] == DECISION and p["budget"] == {
             "fixture_cases": 7, "distinct_original_observable_streams": 6,
             "synthetic_stream_replays": 21, "independent_batch_passes": 7,
             "parameter_searches": 0, "retries": 0, "real_audio_reads": 0,
             "new_speech_calls": 0, "new_native_dsp_calls": 0}, "FROZEN_METHOD")
    need(result["status"] == "PASS_SYNTHETIC_CONTRACT_WITH_IDENTIFIABILITY_COUNTEREXAMPLE"
         and result["decision"] == DECISION and result["method_commit"] == METHOD
         and result["observer_sha256"] == OBSERVER and result["checks_passed"] == len(result["checks"]) == 55
         and all(x["pass"] is True for x in result["checks"])
         and len({x["name"] for x in result["checks"]}) == 55
         and result["fixture_cases"] == 7 and result["distinct_observable_streams"] == 6
         and result["synthetic_stream_replays"] == 21 and result["frames_per_stream"] == 8
         and result["fixed_onset_frame"] == 4 and result["retries"] == 0
         and tuple(x["id"] for x in result["cases"]) == IDS, "FIXTURE_AND_CHECK_INVENTORY")
    for obj in (p, result):
        need(all(obj[k] is False for k in ("promotion_allowed", "physical_target_measurement", "restoration_implemented")),
             "NO_PROMOTION_OR_RESTORATION")
    for obj in (result, execution, independent):
        need(all(obj[k] == 0 for k in ("real_audio_reads", "new_speech_calls", "new_native_dsp_calls"))
             and obj["promotion_allowed"] is False, "NO_REAL_AUDIO_OR_NATIVE")
    need(result["parameter_searches"] == execution["parameter_searches"] == execution["recovery_retries"] == 0,
         "NO_RETRY_OR_SEARCH")
    observed = 0
    ranks = independent["rank_receipts"]
    need(len(ranks) == 56, "RANK_RECEIPTS")
    for ci, row in enumerate(result["cases"]):
        need(len(row["frames"]) == 8, "FRAME_COUNT")
        prior = False
        for i, frame in enumerate(row["frames"]):
            expected = "NO_RENDER_REFERENCE" if frame["basis_energy"] == 0 else "OBSERVED" if prior else "NO_PRIOR_FIT"
            need(frame["frame"] == i and frame["sample_range"] == [i*160, (i+1)*160]
                 and frame["status"] == expected, "FRAME_CONTINUITY_OR_STATUS")
            rank = ranks[ci*8+i]
            need(rank["case"] == row["id"] and rank["frame"] == i and 0 <= rank["rank"] <= 8
                 and frame["next_fit_valid"] is (rank["rank"] == 8), "RANK_IDENTITY")
            if expected == "OBSERVED":
                observed += 1
                need(frame["fit_source_frame"] == i-1 and len(frame["residual_energy"]) == 2
                     and close(sum(frame["residual_energy"]), 2*(frame["common_energy"] + frame["differential_energy"])),
                     "PRIOR_ONLY_ENERGY_IDENTITY")
            else:
                need(all(frame[k] is None for k in ("fit_source_frame", "residual_energy", "common_energy", "differential_energy")),
                     "ABSTENTION")
            prior = frame["next_fit_valid"]
    rows = {x["id"]: x for x in result["cases"]}
    left, right = rows["unmodeled_far"], rows["coherent_near_alias"]
    need(left["input_sha256"] == right["input_sha256"] and left["frames"] == right["frames"]
         and left["fixture_truth_not_observer_input"] != right["fixture_truth_not_observer_input"]
         and len({x["input_sha256"] for x in rows.values()}) == 6, "AMBIGUITY_WITNESS")
    onset = {k: rows[k]["frames"][4] for k in IDS}
    need(max(onset["modeled_far"]["residual_energy"]) <= 1e-12
         and close(onset["common_near"]["common_energy"], 58837056)
         and close(onset["differential_near"]["differential_energy"], 58837056)
         and close(onset["unmodeled_far"]["common_energy"], 57279860), "FIXED_ONSET_WITNESS")
    need(observed == 30 and independent["counts"] == {
        "floating_energies": 120, "frames": 56, "inputs": 7, "integer_energies": 224,
        "next_fit_flags": 56, "previous_fit_ids": 56, "statuses": 56}
         and independent["status"] == "PASS_INDEPENDENT_BATCH_OBSERVABILITY_READBACK_NO_DSP"
         and independent["result_sha256"] == RESULT and independent["frozen_method"] == METHOD
         and independent["ambiguity_byte_exact"] is True
         and 0 <= independent["maximum_relative_energy_difference"] <= 1e-10, "INDEPENDENT_READBACK")
    need(execution["status"] == "PASS_RECOVERY_REPRODUCTION_NOT_ORIGINAL"
         and execution["execution_kind"] == "SYNTHETIC_ENGINEERING_RECOVERY_REPRODUCTION"
         and execution["custody"] == archive["custody"] == CUSTODY
         and execution["original_execution_archive_recovered"] is archive["original_execution_archive_recovered"] is False
         and execution["method_commit"] == METHOD and execution["result_sha256"] == RESULT
         and execution["independent_readback_sha256"] == READBACK
         and execution["sources"] == {"observer_sha256": OBSERVER, "independent_reader_sha256": READER}
         and len(execution["commands"]) == 2 and all(x["returncode"] == 0 for x in execution["commands"]),
         "RECOVERY_NOT_ORIGINAL")
    need(archive["status"] == "PASS_ALL_ARCHIVE_MEMBERS" and archive["archive_sha256"] == ARCHIVE
         and archive["archive_bytes"] == 11596 and archive["regular_members"] == 8 and archive["payload_members"] == 7
         and archive["result_sha256"] == RESULT and archive["independent_readback_sha256"] == READBACK
         and archive["new_native_dsp_calls"] == archive["new_speech_calls"] == 0
         and archive["promotion_allowed"] is False, "ARCHIVE_CUSTODY")


def qualify(changes, git_bytes, root: Path):
    validate_transition(changes, git_bytes, root)
    validate_results(root)
    rejected = 0
    for path in sorted(PATHS):
        before, after = changes[path]
        for mutation in (dict(changes, **{path: (before, after + b"\nmutated\n")}),
                         dict(changes, **{path: (before, None)}),
                         dict(changes, **{path: (after, before)}),
                         {k: v for k, v in changes.items() if k != path}):
            try:
                validate_transition(mutation, git_bytes, root)
            except ValueError:
                rejected += 1
            else:
                raise ValueError("LT6_DELIVERY_NEGATIVE_ACCEPTED:" + path)
    try:
        validate_transition(dict(changes, **{"src/ap_pipeline.c": (b"old", b"new")}), git_bytes, root)
    except ValueError:
        rejected += 1
    else:
        raise ValueError("LT6_DELIVERY_MIXED_PATH_ACCEPTED")
    subprocess.run([sys.executable, "-B", str(root / TEST)], cwd=root, check=True, timeout=90)
    print("PASS_LT6_OBSERVABILITY_RECOVERY_DELIVERY_SCOPE_ONLY", "negative_cases=" + str(rejected),
          "records=" + str(len(RECORDS)), "native_calls=0", "speech_calls=0")

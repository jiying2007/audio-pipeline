#!/usr/bin/env python3
"""Exact delivery of the finite LT5 accounting and rejected LT4 V2.

No DSP execution, no acoustic promotion, no relaxed historical scope. The
published scientific blobs are pinned independently of delivery and old
fixture bytes are restored only after exact verification of the new layer.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

BASE = "7ea6faeaab09dad733677e532c72062b2bb0ea59"
REGISTRY = ".github/research/evidence-index.json"
SCOPE = "tests/validation/frontend_evolution/webrtc_aec3_selection_scope.py"
TEST = "tests/validation/frontend_evolution/test_webrtc_aec3_selection_scope.py"
HELPER = "tests/validation/frontend_evolution/webrtc_aec3_lt5_delivery.py"
LT5 = "docs/research/frontend-evolution-v1/LT5_LEAKAGE_ENERGY_ACCOUNTING_20261130/"
DENSE = "docs/research/frontend-evolution-v1/LT4_DENSE_RENDER_V2_20261130/"
V1 = "docs/research/frontend-evolution-v1/LT4_NEAREND_PROTECTION_20261129/result.json"
PLAN = ".github/research/frontend-evolution-v1/lt4-nearend-dense-render-v2.json"
MODIFIED = frozenset((REGISTRY, SCOPE, TEST))
AFTER_BLOBS = {
    "docs/research/frontend-evolution-v1/LT5_LEAKAGE_ENERGY_ACCOUNTING_20261130/README.zh-CN.md": "16229e99eda5616e5b200cbaed4cd547ebc9f6a4",
    "docs/research/frontend-evolution-v1/LT5_LEAKAGE_ENERGY_ACCOUNTING_20261130/independent-readback.json": "66d28eaec777b034dc3407ebd1144061d97302af",
    "docs/research/frontend-evolution-v1/LT5_LEAKAGE_ENERGY_ACCOUNTING_20261130/independent-readback.py": "3ab35b5f0cae690aa3a76c2b0cc73a3083b40f49",
    "docs/research/frontend-evolution-v1/LT5_LEAKAGE_ENERGY_ACCOUNTING_20261130/result.json": "b69c05dde2d8baef12092f2c2b1c47c0c4f9408d",
    "tests/validation/frontend_evolution/lt5_leakage_energy_audit.py": "9126a0e932fc354e1cee0edc0c8470843ddf5109",
    ".github/research/frontend-evolution-v1/lt4-nearend-dense-render-v2.json": "fe685c670b97f9dd0889c4503ef286031a82096f",
    "docs/research/frontend-evolution-v1/LT4_DENSE_RENDER_V2_20261130/README.zh-CN.md": "10a8659e566411494c23b07a6edf2224d33434b3",
    "docs/research/frontend-evolution-v1/LT4_DENSE_RENDER_V2_20261130/archive-readback.json": "4ebe690da0f242694b2b676ed0041b8271bd6f90",
    "docs/research/frontend-evolution-v1/LT4_DENSE_RENDER_V2_20261130/independent-readback.json": "b4bb84a92985ccc9cbff7c4342121860e4bb8146",
    "docs/research/frontend-evolution-v1/LT4_DENSE_RENDER_V2_20261130/independent-readback.py": "674a747b584e4b524aaae691d8124f32710d5692",
    "docs/research/frontend-evolution-v1/LT4_DENSE_RENDER_V2_20261130/public-summary.json": "cff1d7e097c6af03c825f9eb3815d8977b676356",
    "tests/validation/frontend_evolution/lt4_nearend_protect_dense_v2.c": "7f36abaf71c9ea2018981eccbbd97eed4033befd",
    "tests/validation/frontend_evolution/lt4_nearend_study_dense_v2.py": "fec0d96ec0586d18fd9dac90d0789568b0e5558d",
    ".github/research/evidence-index.json": "4d0feae71672651aab10309b94684b1fa3606a68",
    "tests/validation/frontend_evolution/webrtc_aec3_selection_scope.py": "d34f5512d318e43abb630619dbd8273f726e9fd0",
    "tests/validation/frontend_evolution/test_webrtc_aec3_selection_scope.py": "7d0b5e26e0a0cbb1075d9b96bae497e8820db3d8"
}
NEW_PATHS = frozenset(AFTER_BLOBS) - MODIFIED | {HELPER}
PATHS = NEW_PATHS | MODIFIED
RECORDS = json.loads(r'''[
  {
    "branch": "research/lt5-leakage-energy-audit-20261130",
    "head_sha": "2d0c2a73d8bccb7e50b6b823a5c22f3ef7ebb7d2",
    "status": "ACCEPTED",
    "evidence": [
      "issue:990",
      "parent-issue:657:active",
      "method-freeze:37ecf6e50991529c4028c14faa2031648e9f6416",
      "result-publication:2d0c2a73d8bccb7e50b6b823a5c22f3ef7ebb7d2",
      "result-sha256:9804c872def6c53513593ed66bcf59282e7a8a540aa73a6769790c0d3ceaa347",
      "independent-readback-sha256:e82881669ded4e87a7ec62d0eca217fb64213e15c15ec19c5be3c8812ec2ba38",
      "decision:DESCRIPTIVE_ERROR_ENERGY_ACCOUNTING_NO_NEW_CANDIDATE_NO_PROMOTION;no-GC"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt4-dense-render-v2-frozen-20261130",
    "head_sha": "6cb41ca6b9514156887ea7923ea952a91e07738d",
    "status": "REJECTED",
    "evidence": [
      "issue:989",
      "parent-issue:657:active",
      "source-issue:986",
      "method-freeze:6cb41ca6b9514156887ea7923ea952a91e07738d",
      "result-publication:a708be3c6a34f22ab3c6f03077b817805490dbb5",
      "candidate-c-sha256:79444a97a09fe922aff25e2bb0d7b18803de3d8ea2264e81f88fe7d5984f7607",
      "decision:retain-frozen-rejected-method;no-GC-or-promotion"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt4-dense-render-v2-result-20261130",
    "head_sha": "a708be3c6a34f22ab3c6f03077b817805490dbb5",
    "status": "REJECTED",
    "evidence": [
      "issue:989",
      "parent-issue:657:active",
      "method-freeze:6cb41ca6b9514156887ea7923ea952a91e07738d",
      "result-publication:a708be3c6a34f22ab3c6f03077b817805490dbb5",
      "raw-result-sha256:57f7e166c3ee4031bfcfe3c03787dda55d8e2dd5cd48710e89bf3d1447aadbea",
      "public-summary-sha256:afff653206f2e686aadbd0c501797b20b845dad88bb853f8715bcad8621645f6",
      "independent-readback-sha256:f6a948b27e66de10aaae43bba6af343e989de5bec4526cedf8eb077c9e5e0bc0",
      "archive-sha256:88ab83d3a29246c95aa78fd502f59c1aed5f2fd9f275898e97f61e6af2037d93",
      "decision:CANDIDATE_REJECTED_BY_FIXED_GUARDS_NO_PROMOTION;no-GC"
    ],
    "gc_eligible": false,
    "auto_gc": false
  }
]''')
RAW_RESULT = "57f7e166c3ee4031bfcfe3c03787dda55d8e2dd5cd48710e89bf3d1447aadbea"
SOURCE = "2cb08ccd9a3144b268e3a0bf301e5890143b070074420bbd254ba10b5e0428ea"
ARCHIVE = "88ab83d3a29246c95aa78fd502f59c1aed5f2fd9f275898e97f61e6af2037d93"
METHOD = "6cb41ca6b9514156887ea7923ea952a91e07738d"
PAIRS = ((1673, 1919, 0), (1673, 1919, 2), (1988, 1993, 0), (1988, 1993, 2))


def need(ok, reason):
    if not ok:
        raise ValueError("LT5_DELIVERY_" + reason)


def git_blob(data: bytes) -> str:
    return hashlib.sha1(("blob " + str(len(data)) + "\0").encode() + data).hexdigest()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def expected_registry(git_bytes) -> bytes:
    frozen = git_bytes(BASE, REGISTRY)
    data = json.loads(frozen)
    need(len(data["records"]) == 94, "REGISTRY_BASE_CARDINALITY")
    existing = {row["branch"] for row in data["records"]}
    need(all(row["branch"] not in existing for row in RECORDS), "REGISTRY_DUPLICATE")
    suffix = b"\n  ]\n}\n"
    need(frozen.endswith(suffix), "REGISTRY_LAYOUT")
    addition = ",\n".join("\n".join("    " + line for line in
                                  json.dumps(row, indent=2, ensure_ascii=False).splitlines())
                           for row in RECORDS).encode()
    result = frozen[:-len(suffix)] + b",\n" + addition + suffix
    data["records"].extend(RECORDS)
    need(json.loads(result) == data, "REGISTRY_HISTORY_CHANGED")
    return result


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
    return path.startswith((LT5, DENSE))


def claims(changes):
    if any(path in NEW_PATHS or result_path(path) for path in changes):
        return True
    return REGISTRY in changes and any(row["branch"].encode() in value
        for row in RECORDS for value in changes[REGISTRY] if value is not None)


def validate_new_addition(path, before, after, root):
    need(path in NEW_PATHS and before is None and type(after) is bytes,
         "PUBLISHED_REWRITE_OR_DELETION:" + path)
    if path in AFTER_BLOBS:
        need(git_blob(after) == AFTER_BLOBS[path], "REGISTERED_BLOB_MISMATCH:" + path)
    else:
        need(path == HELPER and after == (root / HELPER).read_bytes()
             and b"def validate_transition(" in after and b"def qualify(" in after,
             "HELPER_IDENTITY")


def validate_transition(changes, git_bytes, root):
    need(set(changes) == PATHS, "EXACT_PATH_SET_REQUIRED")
    for path, (before, after) in changes.items():
        need(type(after) is bytes and after == (root / path).read_bytes(),
             "WORKTREE_OR_DELETION:" + path)
        if path in MODIFIED:
            need(before == git_bytes(BASE, path), "UNREGISTERED_PREDECESSOR:" + path)
            need(git_blob(after) == AFTER_BLOBS[path], "REGISTERED_BLOB_MISMATCH:" + path)
        else:
            validate_new_addition(path, before, after, root)
    need(changes[REGISTRY][1] == expected_registry(git_bytes), "CUSTODY_APPEND_CHANGED")


def load(root, path):
    return json.loads((root / path).read_bytes())


def close(a, b):
    return math.isfinite(a) and math.isfinite(b) and math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10)


def validate_results(root):
    old = load(root, V1)
    plan = load(root, PLAN)
    result = load(root, DENSE + "public-summary.json")
    reader = load(root, DENSE + "independent-readback.json")
    archive = load(root, DENSE + "archive-readback.json")
    energy = load(root, LT5 + "result.json")
    energy_reader = load(root, LT5 + "independent-readback.json")
    need(digest((root / V1).read_bytes()) == "a1ca5157549a2656ea26d8d1ec3c2dcdf87234e2945b66f55a01ac3868f22d7c",
         "V1_RESULT_IDENTITY")
    need(plan["experiment_id"] == "LT4-CAUSAL-DENSE-RENDER-NLMS-POSTFILTER-V2"
         and plan["budget"] == {"aec3_speech_calls": 4, "postfilter_streams": 4, "capture_seconds": 64,
                                "wall_seconds": 120, "retries": 0, "parameter_searches": 0}
         and all(value is False for value in plan["authority"].values())
         and plan["candidate"]["render_taps"] == 128 and plan["candidate"]["render_stride_samples"] == 4
         and plan["candidate"]["differential_mic_taps"] == 16
         and plan["candidate"]["state_bytes"] == 12904
         and plan["metrics"]["required_per_case"]["far_attenuation_delta_db_min"] == -0.5
         and plan["metrics"]["required_per_case"]["double_si_sdr_delta_db_min"] == 0.5,
         "V2_FROZEN_PLAN")
    need(result["decision"] == "CANDIDATE_REJECTED_BY_FIXED_GUARDS_NO_PROMOTION"
         and result["raw_result_sha256"] == RAW_RESULT and result["speech_calls"] == result["candidate_calls"] == 4
         and result["capture_seconds"] == 64 and 0 < result["wall_seconds"] <= 120
         and result["retries"] == result["parameter_searches"] == 0
         and not any(result[k] for k in ("promotion_allowed", "independent_blind", "physical_target_measurement"))
         and len(result["rows"]) == 4 and len(old["rows"]) == 4, "V2_RESULT_DISPOSITION")
    far_fail = primary_fail = shared = 0
    for row, prior, pair in zip(result["rows"], old["rows"], PAIRS):
        need(tuple(row["pair"] + [row["mismatch_samples"]]) == pair
             and tuple(prior["pair"] + [prior["mismatch_samples"]]) == pair, "CASE_IDENTITY")
        d, stats = row["delta"], row["protector_stats"]
        need(all(math.isfinite(v) for v in [d["double_si_sdr_db"], d["double_nmse"],
             d["near_si_sdr_db"], *d["far_attenuation_db"]]) and len(d["far_attenuation_db"]) == 2,
             "NONFINITE_METRIC")
        guard = stats["changed"] > 0 and d["double_si_sdr_db"] >= 0.5 and d["double_nmse"] <= 0 \
            and d["near_si_sdr_db"] >= -0.1 and min(d["far_attenuation_db"]) >= -0.5 \
            and d["endpoints"] <= 0 and stats["clips"] == 0
        need(not guard and row["guards_pass"] is False and stats["samples"] == 256000
             and stats["clips"] == 0 and d["near_si_sdr_db"] == 0 and d["endpoints"] == 0
             and d["double_nmse"] < 0, "V2_GUARD")
        far_fail += min(d["far_attenuation_db"]) < -0.5
        primary_fail += d["double_si_sdr_db"] < 0.5
        names = {"mic2.s16", "beam.s16", "render.s16", "target.f64", "echo.f64", "baseline.s16", "linear.f32"}
        need(set(row["shared_input_hashes"]) == names, "V1_SHARED_SET")
        for key, value in row["shared_input_hashes"].items():
            need(value == prior["raw_hashes"][key], "V1_SHARED_HASH:" + key)
            shared += 1
    need((far_fail, primary_fail, shared) == (2, 2, 28), "V2_FIXED_FAILURE_COUNTS")
    need(reader["status"] == "PASS_INDEPENDENT_BYTE_AND_METRIC_READBACK_NO_NEW_DSP"
         and reader["frozen_method"] == METHOD and reader["source_archive_sha256"] == SOURCE
         and reader["raw_result_sha256"] == RAW_RESULT and reader["metric_scalar_comparisons"] == 88
         and reader["maximum_absolute_metric_difference"] <= 5e-14
         and reader["frame_receipts_checked"] == 6400 and reader["raw_files_rehashed"] == 56
         and reader["source_files_rehashed"] == 44 and reader["v1_shared_hashes_equal"] == 28
         and reader["dual_mic_sample_frames"] == 1024000
         and reader["new_native_calls"] == reader["new_speech_calls"] == 0
         and reader["promotion_allowed"] is False, "V2_INDEPENDENT_READBACK")
    need(archive["status"] == "PASS_ALL_ARCHIVE_MEMBERS" and archive["archive_sha256"] == ARCHIVE
         and archive["archive_bytes"] == 21034328 and archive["regular_members"] == 79
         and archive["payload_members"] == 78 and archive["raw_result_sha256"] == RAW_RESULT
         and archive["independent_reader_sha256"] == digest((root / (DENSE + "independent-readback.py")).read_bytes())
         and archive["independent_receipt_sha256"] == digest((root / (DENSE + "independent-readback.json")).read_bytes())
         and archive["public_summary_sha256"] == digest((root / (DENSE + "public-summary.json")).read_bytes())
         and archive["new_native_calls"] == archive["new_speech_calls"] == 0
         and archive["promotion_allowed"] is False, "V2_ARCHIVE_READBACK")
    need(energy["decision"] == "DESCRIPTIVE_ERROR_ENERGY_ACCOUNTING_NO_NEW_CANDIDATE_NO_PROMOTION"
         and energy["prior_result_sha256"] == digest((root / V1).read_bytes())
         and energy["new_dsp_calls"] == energy["new_speech_calls"] == energy["parameter_searches"] == energy["reserved_audio_reads"] == 0
         and energy["promotion_allowed"] is False and len(energy["cases"]) == 4, "LT5_ACCOUNTING_DISPOSITION")
    failed = 0
    spans = {"far1": [17600, 62400], "near": [65600, 126400],
             "double": [129600, 190400], "far2": [209600, 238400]}
    for row, prior, pair in zip(energy["cases"], old["rows"], PAIRS):
        need(tuple(row["pair"] + [row["mismatch_samples"]]) == pair
             and [w["span"] for w in row["windows"]] == ["far1", "near", "double", "far2"], "LT5_WINDOWS")
        for w in row["windows"]:
            span = w["span"]
            need(w["reference_sample_range"] == spans[span]
                 and w["output_sample_range"] == [n + 128 for n in spans[span]], "LT5_ALIGNMENT")
            net = w["candidate_error_energy"] - w["baseline_error_energy"]
            need(close(net, w["correction_energy"] + w["twice_error_correction_inner_product"])
                 and close(net, w["net_error_energy_change"]), "LT5_ENERGY_IDENTITY")
            if span.startswith("far"):
                n = w["integer_energy_numerators"]
                need(all(type(v) is int for v in n.values()) and n["delta"] == n["candidate"] - n["baseline"]
                     and n["delta"] == n["correction"] + n["cross"], "LT5_INTEGER_IDENTITY")
                db = 10 * math.log10((w["baseline_error_energy"] + 1e-12) / (w["candidate_error_energy"] + 1e-12))
                budget = (w["baseline_error_energy"] + 1e-12) * (10**0.05 - 1)
                need(close(db, w["far_attenuation_delta_db"]) and close(db, prior["delta"]["far_attenuation_db"][0 if span == "far1" else 1])
                     and close(budget, w["allowed_net_energy_increase"]) and w["guard_failed"] == (db < -0.5), "LT5_FAR_RECONCILE")
                if w["guard_failed"]:
                    failed += 1
                    need(w["twice_error_correction_inner_product"] < 0 and w["correction_energy"] > budget, "LT5_FAILED_BUDGET")
            elif span == "near":
                need(w["correction_energy"] == 0 and w["changed_samples_in_span"] == 0, "LT5_NEAR_UNCHANGED")
            else:
                need(net < 0 and close(net / w["target_energy"], prior["delta"]["double_nmse"]), "LT5_DOUBLE_RECONCILE")
    need(failed == 6 and energy_reader["windows_checked"] == 16
         and energy_reader["float_energy_scalar_checks"] == 80 and energy_reader["exact_integer_checks"] == 40
         and energy_reader["failed_far_windows"] == 6 and energy_reader["frozen_result_sha256"] == digest((root / (LT5 + "result.json")).read_bytes())
         and energy_reader["new_dsp_calls"] == energy_reader["new_speech_calls"] == 0
         and energy_reader["promotion_allowed"] is False, "LT5_INDEPENDENT_READBACK")


def qualify(changes, git_bytes, root: Path):
    validate_transition(changes, git_bytes, root)
    validate_results(root)
    rejected = 0
    for path in sorted(PATHS):
        before, after = changes[path]
        mutations = (dict(changes, **{path: (before, after + b"\nmutated\n")}),
                     dict(changes, **{path: (before, None)}),
                     dict(changes, **{path: (after, before)}),
                     {key: value for key, value in changes.items() if key != path})
        for mutation in mutations:
            try:
                validate_transition(mutation, git_bytes, root)
            except ValueError:
                rejected += 1
            else:
                raise ValueError("LT5_DELIVERY_NEGATIVE_ACCEPTED:" + path)
    try:
        validate_transition(dict(changes, **{"src/ap_pipeline.c": (b"old", b"new")}), git_bytes, root)
    except ValueError:
        rejected += 1
    else:
        raise ValueError("LT5_DELIVERY_MIXED_PATH_ACCEPTED")
    subprocess.run([sys.executable, "-B", str(root / TEST)], cwd=root, check=True, timeout=90)
    print("PASS_LT5_DENSE_V2_DELIVERY_SCOPE_ONLY", "negative_cases=" + str(rejected),
          "records=" + str(len(RECORDS)), "native_calls=0", "speech_calls=0")

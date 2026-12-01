#!/usr/bin/env python3
"""Exact LT7 synthetic conditional-bound delivery, never physical admission."""
from __future__ import annotations
import json
from pathlib import Path
import subprocess
import sys

from webrtc_aec3_lt5_delivery import digest, git_blob, load

BASE = "eb0a81d8a1cdba69d8724f9fb022926f1e4a6104"
METHOD = "65c382ee3f046112bdc8eda72a2ff22344b89b96"
PUBLICATION = "1773822ab40916170ff57436d36f38054c89be1d"
REGISTRY = ".github/research/evidence-index.json"
SCOPE = "tests/validation/frontend_evolution/webrtc_aec3_selection_scope.py"
TEST = "tests/validation/frontend_evolution/test_webrtc_aec3_selection_scope.py"
HELPER = "tests/validation/frontend_evolution/webrtc_aec3_lt7_delivery.py"
DIRECTORY = "docs/research/frontend-evolution-v1/LT7_CONDITIONAL_NEAR_BOUND_20261201/"
PLAN = ".github/research/frontend-evolution-v1/lt7-conditional-near-bound-v1.json"
MODIFIED = frozenset((REGISTRY, SCOPE, TEST))
AFTER_BLOBS = {
    ".github/research/frontend-evolution-v1/lt7-conditional-near-bound-v1.json": "d033120efec5f4f2b5816bd0450638c2ef06856a",
    "docs/research/frontend-evolution-v1/LT7_CONDITIONAL_NEAR_BOUND_20261201/README.zh-CN.md": "4c1cc626ea2e95cdc544cbeb2b222100ed9754ad",
    "docs/research/frontend-evolution-v1/LT7_CONDITIONAL_NEAR_BOUND_20261201/archive-readback.json": "b46548fb2b3965d61e2c224377a340af62a8e1c1",
    "docs/research/frontend-evolution-v1/LT7_CONDITIONAL_NEAR_BOUND_20261201/execution.json": "6f8b4d0a3b2e0908426d1181dc86fefbde2502e8",
    "docs/research/frontend-evolution-v1/LT7_CONDITIONAL_NEAR_BOUND_20261201/independent-readback.json": "c413222c3f1c0fa170652b465717a4fd0e2afd35",
    "docs/research/frontend-evolution-v1/LT7_CONDITIONAL_NEAR_BOUND_20261201/independent-readback.py": "6cd1d9602f9e51364589db740ff1c23d537373a2",
    "docs/research/frontend-evolution-v1/LT7_CONDITIONAL_NEAR_BOUND_20261201/result.json": "d986ddeccccdcc20e3db9cf30a764f429bcfd604",
    "tests/validation/frontend_evolution/lt7_conditional_bound.c": "4eb9642b2b720588585e0afb74c6f814ce1b8be8",
    "tests/validation/frontend_evolution/lt7_conditional_bound_test.py": "8f8d41b0d6222cdfa392e340859c5e82bd47c403",
    ".github/research/evidence-index.json": "1774895956de0c0c2cedd0a798d4243aea6f18bb",
    "tests/validation/frontend_evolution/webrtc_aec3_selection_scope.py": "42945340d98e55fa853bd7aba01d81c7f2151079",
    "tests/validation/frontend_evolution/test_webrtc_aec3_selection_scope.py": "0f56be18b7019aeb4eb927fea024bc3e38ad391e"
}
NEW_PATHS = (frozenset(AFTER_BLOBS) - MODIFIED) | {HELPER}
PATHS = NEW_PATHS | MODIFIED
RECORDS = json.loads(r'''[
  {
    "branch": "research/lt7-conditional-bound-frozen-20261201",
    "head_sha": "65c382ee3f046112bdc8eda72a2ff22344b89b96",
    "status": "ACCEPTED",
    "evidence": [
      "issue:994",
      "parent-issue:657:active",
      "method-freeze:65c382ee3f046112bdc8eda72a2ff22344b89b96",
      "source-sha256:b1a8385d10be71b5a81c72ce8e09006a963c2d50fa722ae0f7cba6d77a531735",
      "harness-sha256:46a4392b2fef53375b37a4492b557c5b98885429433a44c69c2db0bb1ed19d14",
      "decision:retain-synthetic-assumption-contract;no-GC-or-promotion"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt7-conditional-bound-result-20261201",
    "head_sha": "1773822ab40916170ff57436d36f38054c89be1d",
    "status": "ACCEPTED",
    "evidence": [
      "issue:994",
      "parent-issue:657:active",
      "method-freeze:65c382ee3f046112bdc8eda72a2ff22344b89b96",
      "result-publication:1773822ab40916170ff57436d36f38054c89be1d",
      "result-sha256:23182a39b951e627500d3e3fa86b6dfa307db63acc36345de77f8ce3ff2cda51",
      "independent-readback-sha256:665a77fda3f536f66948f90e45327d0dded1f614384eb828ed365ad3e3c7d486",
      "archive-sha256:5bae8c9b0f375b405ec142643b351f971a1ea1a916751f0e2630d3eae0249d2e",
      "decision:CONDITIONAL_BOUND_CONTRACT_ONLY_NO_RESTORATION_NO_PROMOTION;retain-outside-assumption-counterexample;no-GC"
    ],
    "gc_eligible": false,
    "auto_gc": false
  }
]''')
RESULT = "23182a39b951e627500d3e3fa86b6dfa307db63acc36345de77f8ce3ff2cda51"
READBACK = "665a77fda3f536f66948f90e45327d0dded1f614384eb828ed365ad3e3c7d486"
ARCHIVE = "5bae8c9b0f375b405ec142643b351f971a1ea1a916751f0e2630d3eae0249d2e"
SOURCE = "b1a8385d10be71b5a81c72ce8e09006a963c2d50fa722ae0f7cba6d77a531735"
HARNESS = "46a4392b2fef53375b37a4492b557c5b98885429433a44c69c2db0bb1ed19d14"
LIBRARY = "a8db10330e217558d1520ca0355188a3475dcd481f2fe922b2e67de4321a50ce"
DECISION = "CONDITIONAL_BOUND_CONTRACT_ONLY_NO_RESTORATION_NO_PROMOTION"
AUTHORITY = "SYNTHETIC_ASSUMPTION_NOT_PHYSICAL_ATTESTATION"


def need(ok, reason):
    if not ok:
        raise ValueError("LT7_DELIVERY_" + reason)


def expected_registry(git_bytes):
    frozen = git_bytes(BASE, REGISTRY)
    obj = json.loads(frozen)
    need(len(obj["records"]) == 99, "REGISTRY_BASE_CARDINALITY")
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


def validate_results(root):
    p = load(root, PLAN)
    result = load(root, DIRECTORY + "result.json")
    independent = load(root, DIRECTORY + "independent-readback.json")
    execution = load(root, DIRECTORY + "execution.json")
    archive = load(root, DIRECTORY + "archive-readback.json")
    need(digest((root / (DIRECTORY + "result.json")).read_bytes()) == RESULT
         and digest((root / (DIRECTORY + "independent-readback.json")).read_bytes()) == READBACK,
         "RESULT_READBACK_IDENTITY")
    expected_sources = {
        "tests/validation/frontend_evolution/lt7_conditional_bound.c": SOURCE,
        "tests/validation/frontend_evolution/lt7_conditional_bound_test.py": HARNESS}
    need({x["path"]: x["sha256"] for x in p["sources"]} == expected_sources, "METHOD_SOURCE_INVENTORY")
    for row in p["sources"]:
        raw = (root / row["path"]).read_bytes()
        need(digest(raw) == row["sha256"] and git_blob(raw) == row["git_blob"], "METHOD_SOURCE_IDENTITY")
    need(p["experiment_id"] == "LT7-CONDITIONAL-NEAR-LOWER-BOUND-V1"
         and p["issue"] == 994 and p["predecessor"] == 992 and p["predecessor_delivery"] == 993
         and p["authority"] == AUTHORITY and p["frame_samples"] == 160 and p["sample_type"] == "S16"
         and p["certificate"]["external_attestation_required_for_real_usage"] is True
         and p["kernel"]["heap"] is p["kernel"]["output_audio"] is False
         and p["fixture"]["case_count"] == 1225 and p["fixture"]["boundary_cases"] == 26
         and p["fixture"]["nuisance_bound_norm"] == 3
         and p["fixture"]["differential_permutation"] == "(37*i+17)%1225"
         and p["budget"] == {"compile_calls":1,"synthetic_harness_calls":1,"parameter_searches":0,
                            "retries":0,"new_aec3_calls":0,"new_speech_calls":0,"real_audio_reads":0}
         and p["decision"] == DECISION, "FROZEN_CONTRACT")
    need(result["status"] == "PASS_CONDITIONAL_BOUND_CONTRACT_WITH_OUTSIDE_ASSUMPTION_WITNESS"
         and result["decision"] == DECISION and result["method_commit"] == METHOD
         and result["certificate_kind"] == AUTHORITY and result["frame_samples"] == 160
         and result["source_sha256"] == SOURCE and result["harness_sha256"] == HARNESS
         and result["library_sha256"] == LIBRARY and result["machine"] == "x86_64", "RESULT_IDENTITY")
    counts = {"both_near_zero_cases":1,"cases":1225,"component_soundness_checks":2450,
              "conditional_positive":720,"exact_reference_matches":1225,
              "false_positive_both_near_zero":0,"indeterminate":505,"zero_near_component_checks":50}
    need(result["counts"] == independent["counts"] == counts
         and result["boundary_cases"] == result["exact_boundary_reference_matches"] == independent["boundary_cases"] == 26,
         "FIXED_COUNTS")
    witness = {"actual_near_energy":0,"actual_nuisance_energy":16,"declared_nuisance_norm_upper":3,
               "reported_conditional_lower_energy":1,"within_contract":False,
               "interpretation":"INVALID_ASSUMPTION_CAN_FALSE_POSITIVE"}
    need(result["outside_assumption_witness"] == witness and independent["outside_assumption_counterexample_retained"] is True,
         "OUTSIDE_ASSUMPTION_WITNESS")
    need(independent["status"] == "PASS_INDEPENDENT_INTEGER_ROW_READBACK_NO_NEW_C_CALLS"
         and independent["method_commit"] == METHOD and independent["result_sha256"] == RESULT
         and independent["exact_integer_result_fields_checked"] == 5*(1225+26)
         and independent["actual_nuisance_assumption_violations_in_valid_family"] == independent["new_c_calls"] == 0,
         "INDEPENDENT_READBACK")
    need(execution["status"] == "PASS" and execution["method_commit"] == METHOD
         and execution["compile_calls"] == execution["harness_calls"] == 1
         and execution["result_sha256"] == RESULT and execution["library_sha256"] == LIBRARY
         and execution["source_sha256"] == SOURCE and execution["harness_sha256"] == HARNESS
         and len(execution["commands"]) == 2 and all(x["returncode"] == 0 for x in execution["commands"]),
         "EXECUTION_IDENTITY")
    need(result["retries"] == execution["retries"] == result["parameter_searches"] == execution["parameter_searches"] == 0,
         "NO_RETRY_SEARCH")
    for obj in (p, result):
        need(all(obj[k] is False for k in ("restoration_implemented","physical_target_measurement","promotion_allowed")),
             "NO_RESTORATION_OR_PHYSICAL_PROMOTION")
    for obj in (result, independent, execution):
        need(all(obj[k] == 0 for k in ("real_audio_reads","new_speech_calls","new_aec3_calls"))
             and obj["promotion_allowed"] is False, "NO_REAL_AUDIO_OR_AEC3")
    need(archive["status"] == "PASS_ALL_ARCHIVE_MEMBERS" and archive["archive_sha256"] == ARCHIVE
         and archive["archive_bytes"] == 26602 and archive["regular_members"] == 12 and archive["payload_members"] == 11
         and archive["result_sha256"] == RESULT and archive["independent_readback_sha256"] == READBACK
         and archive["new_c_calls"] == archive["new_aec3_calls"] == archive["new_speech_calls"] == 0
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
                raise ValueError("LT7_DELIVERY_NEGATIVE_ACCEPTED:" + path)
    try:
        validate_transition(dict(changes, **{"src/ap_pipeline.c": (b"old", b"new")}), git_bytes, root)
    except ValueError:
        rejected += 1
    else:
        raise ValueError("LT7_DELIVERY_MIXED_PATH_ACCEPTED")
    subprocess.run([sys.executable, "-B", str(root / TEST)], cwd=root, check=True, timeout=90)
    print("PASS_LT7_CONDITIONAL_BOUND_DELIVERY_SCOPE_ONLY", "negative_cases=" + str(rejected),
          "records=" + str(len(RECORDS)), "new_c_calls=0", "native_calls=0", "speech_calls=0")

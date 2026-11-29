"""Exact post-LT2 delivery: two custody records and one passive replay.

This layer is support-only and does not select a native engineering job.
It reuses the existing scope job and validates the complete actual diff.
The original scientific method/result and historical scope are immutable.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from functools import lru_cache

BASE = "478fc34d1ef86099d4c9a9303d7dea0dbf678690"
LT2_MAIN = "5a05396a686cd38ec3da703070e959d92eaab68a"
PUBLICATION = "24ef2aebe47fbffb42b98681ac047bd988d22801"
METHOD_REVISION = "5805ae6c249413b489da0345dcbb12afae437622"
REL = "tests/validation/frontend_evolution/"
DIRECTORY = "docs/research/frontend-evolution-v1/AEC3_DOMINANT_NEAREND_REPLAY_20261129"
REGISTRY = ".github/research/evidence-index.json"
HELPER = "tests/validation/frontend_evolution/webrtc_aec3_lt3_delivery.py"
METHOD = REL + "aec3_dominant_nearend_replay.py"
F07_TEST = REL + "test_webrtc_aec3_linear_tap_ci.py"
AP_PATHS = (REL + "ap_current_ci.py", REL + "test_ap_current_ci.py")
PUBLISHED = (METHOD, DIRECTORY + "/README.zh-CN.md",
             DIRECTORY + "/result.json", DIRECTORY + "/independent-readback.json")
MODIFIED = (REGISTRY, REL + "webrtc_aec3_selection_scope.py",
            REL + "test_webrtc_aec3_selection_scope.py", F07_TEST)
READER = DIRECTORY + "/independent-readback.py"
NEW_PATHS = (*PUBLISHED, READER, HELPER)
PATHS = frozenset((*NEW_PATHS, *MODIFIED))
AFTER_BLOBS = {
  "tests/validation/frontend_evolution/webrtc_aec3_selection_scope.py": "6550424d29eee57034a681dac27ccee55cc8448c",
  "tests/validation/frontend_evolution/test_webrtc_aec3_selection_scope.py": "6630991d34c7f224a967c957d0f2bbdd31c7263b",
  "tests/validation/frontend_evolution/test_webrtc_aec3_linear_tap_ci.py": "d3e4d13e7860b8551a353325651bfcada2bf6665",
  ".github/research/evidence-index.json": "405537b8be2dfb6cb47a759074bef255b7a4245b",
  "docs/research/frontend-evolution-v1/AEC3_DOMINANT_NEAREND_REPLAY_20261129/independent-readback.py": "9e55cf3f0310df369782e71186e521826771723c"
}
RECORDS = [
  {
    "branch": "research/fe03-source-recovery-frozen-20261129",
    "head_sha": "9b5031b5ef2ccd2ea85f1a6ea782236e52e32de9",
    "status": "ACCEPTED",
    "evidence": [
      "issue:982",
      "pr:983:merged",
      "parent-issue:657:active",
      "source-control-ancestor:8f5dd6b625905fb5e066df66ca4b2b915d0a1ed5",
      "publication-verify:46164401805",
      "main:478fc34d1ef86099d4c9a9303d7dea0dbf678690",
      "main-recovery-artifact:15287875134",
      "main-recovery-readback-sha256:11a2e87da62da2f510ec73bc3128300e8ba20920680685c7f37aa0d42d6d4e32",
      "decision:retain-exact-historical-source-and-transport-fixture-ancestors;source-only-custody;no-gc-or-promotion"
    ],
    "gc_eligible": False,
    "auto_gc": False
  },
  {
    "branch": "research/f07-lt3-frozen-replay-20261129",
    "head_sha": "24ef2aebe47fbffb42b98681ac047bd988d22801",
    "status": "ACCEPTED",
    "evidence": [
      "issue:984",
      "parent-issue:657:active",
      "method-freeze:5805ae6c249413b489da0345dcbb12afae437622",
      "result:docs/research/frontend-evolution-v1/AEC3_DOMINANT_NEAREND_REPLAY_20261129/result.json",
      "result-sha256:f253c132bdfca0421de77c910a2b76158180bc04ff3b6371f4edbf83bfdd851d",
      "independent-readback-sha256:ce082243bd4ff482ec200b2bc846ab2ee524ae88853f6775234a85a6e309db2a",
      "decision:retain-frozen-passive-replay-and-no-exposure-result;no-new-dsp;no-promotion-or-gc"
    ],
    "gc_eligible": False,
    "auto_gc": False
  }
]
SHA256 = {
    METHOD: "17853e2d96c75f9fd8e933e6bee78b0004014b280911bf38e4a45cfcb7d9afc5",
    DIRECTORY + "/result.json": "f253c132bdfca0421de77c910a2b76158180bc04ff3b6371f4edbf83bfdd851d",
    DIRECTORY + "/independent-readback.json": "ce082243bd4ff482ec200b2bc846ab2ee524ae88853f6775234a85a6e309db2a",
    READER: "b0b101e9e7416d2e5b53c2ed5414e571fc3d86c7b65e5aa250e9f3fb3008a811",
}


def need(ok, reason):
    if not ok:
        raise ValueError("LT3_DELIVERY_" + reason)


def blob(data):
    # Exact Git object identity; science bytes also have pinned SHA-256 below.
    return hashlib.sha1(("blob " + str(len(data)) + "\0").encode() + data).hexdigest()


def expected_registry(git_bytes):
    frozen = git_bytes(BASE, REGISTRY)
    data = json.loads(frozen)
    need(len(data["records"]) == 89, "REGISTRY_BASE_CARDINALITY")
    names = {row["branch"] for row in data["records"]}
    need(all(row["branch"] not in names for row in RECORDS), "REGISTRY_DUPLICATE")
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


def historical_ap_view(path, data, git_bytes):
    need(path in AP_PATHS, "AP_VIEW_PATH")
    original = git_bytes(LT2_MAIN, path)
    need(data in (original, git_bytes(BASE, path)), "AP_VIEW_UNKNOWN_BYTES")
    return original


def historical_f07_test_view(data, git_bytes):
    if blob(data) == AFTER_BLOBS[F07_TEST]:
        return git_bytes(BASE, F07_TEST)
    return data


def claims(changes):
    if any(path in NEW_PATHS or path.startswith(DIRECTORY + "/") for path in changes):
        return True
    if REGISTRY in changes:
        return any(row["branch"].encode() in value
                   for row in RECORDS for value in changes[REGISTRY] if value is not None)
    return False


def validate_transition(changes, git_bytes, root):
    need(set(changes) == PATHS, "EXACT_PATH_SET_REQUIRED")
    for path, (before, after) in changes.items():
        need(type(after) is bytes and after == (root / path).read_bytes(), "WORKTREE_OR_DELETION:" + path)
        if path in MODIFIED:
            need(before == git_bytes(BASE, path), "UNREGISTERED_PREDECESSOR:" + path)
        else:
            need(before is None, "PUBLISHED_REWRITE:" + path)
        if path in AFTER_BLOBS:
            need(blob(after) == AFTER_BLOBS[path], "REGISTERED_BLOB_MISMATCH:" + path)
        if path in PUBLISHED:
            need(after == git_bytes(PUBLICATION, path), "FROZEN_PUBLICATION_CHANGED:" + path)
        if path in SHA256:
            need(hashlib.sha256(after).hexdigest() == SHA256[path], "SCIENCE_SHA256_MISMATCH:" + path)
    need(changes[METHOD][1] == git_bytes(METHOD_REVISION, METHOD), "FROZEN_METHOD_CHANGED")
    need(changes[REGISTRY][1] == expected_registry(git_bytes), "CUSTODY_APPEND_CHANGED")


def qualify(changes, git_bytes, root):
    """Actual hosted pure tests, only after exact transition admission."""
    read = lru_cache(maxsize=64)(git_bytes)
    validate_transition(changes, read, root)
    result = json.loads(changes[DIRECTORY + "/result.json"][1])
    independent = json.loads(changes[DIRECTORY + "/independent-readback.json"][1])
    need(result["decision"] == "NO_PRIMARY_STATE_CHANGE_ON_FROZEN_INPUT_NO_PROMOTION"
         and result["primary_support"] == [1525, 1976]
         and not result["baseline_mismatch_indices"] and not result["candidate"]["changed_indices"]
         and result["baseline_all"]["blocks"] == 4000 and result["baseline_primary"]["active"] == 0
         and result["native_calls"] == result["speech_calls"] == result["threshold_searches"] == 0
         and result["promotion_allowed"] is False and result["feedback_recomputed"] is False
         and independent["status"] == "PASS_INDEPENDENT_STATE_AND_RAW_EXPOSURE_READBACK"
         and independent["result_sha256"] == SHA256[DIRECTORY + "/result.json"]
         and independent["trace_sha256"] == result["trace_sha256"]
         and independent["baseline_exact_state_matches"] == independent["bounded_unbounded_full_vector_equal_blocks"] == 4000
         and independent["bounded_unbounded_full_word_equal_count"] == 260000
         and independent["new_native_calls"] == independent["new_speech_calls"] == 0
         and independent["promotion_allowed"] is False, "RECEIPT_SCOPE_OR_EXPOSURE")
    rejected = 0
    negative = []
    for path in sorted(PATHS):
        before, after = changes[path]
        negative.append(dict(changes, **{path: (before, after + b"\nchanged\n")}))
        negative.append(dict(changes, **{path: (before, None)}))
        negative.append(dict(changes, **{path: (after, before)}))
        negative.append({key: value for key, value in changes.items() if key != path})
    negative.append(dict(changes, **{"src/ap_pipeline.c": (b"old", b"new")}))
    for mutation in negative:
        try:
            validate_transition(mutation, read, root)
        except ValueError:
            rejected += 1
        else:
            raise ValueError("LT3_DELIVERY_NEGATIVE_ACCEPTED")
    # Reuse the exact frozen method's synthetic state-machine self-test.
    # No archive argument, no native invocation, no repeated science.
    subprocess.run([sys.executable, "-B", str(root / METHOD), "--self-test"],
                   cwd=root, check=True, timeout=30)
    # Historical scope tests use original public ranges and exact byte views,
    # not the assumption that every future working tree is their old revision.
    for name in ("test_webrtc_aec3_selection_scope.py", "test_webrtc_aec3_linear_tap_ci.py"):
        subprocess.run([sys.executable, "-B", str(root / REL / name)],
                       cwd=root, check=True, timeout=60)
    print("PASS_LT3_DELIVERY_SCOPE_ONLY", "negative_cases=" + str(rejected),
          "published_files=" + str(len(PUBLISHED)), "native_calls=0", "speech_calls=0")

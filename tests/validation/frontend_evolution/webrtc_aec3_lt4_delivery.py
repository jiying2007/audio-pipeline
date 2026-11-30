"""Exact LT4 source, method and rejected-result delivery gate."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import subprocess
import sys

BASE = "c080dc8485925bf30221745b7111f046afa465d2"
REGISTRY = ".github/research/evidence-index.json"
SCOPE = "tests/validation/frontend_evolution/webrtc_aec3_selection_scope.py"
TEST = "tests/validation/frontend_evolution/test_webrtc_aec3_selection_scope.py"
HELPER = "tests/validation/frontend_evolution/webrtc_aec3_lt4_delivery.py"
SOURCE_DIRECTORY = "docs/research/frontend-evolution-v1/LT4_DEVELOPMENT_SOURCE_20261129"
RESULT_DIRECTORY = "docs/research/frontend-evolution-v1/LT4_NEAREND_PROTECTION_20261129"
SOURCE_RESULT = SOURCE_DIRECTORY + "/result.json"
SOURCE_READBACK = SOURCE_DIRECTORY + "/independent-readback.json"
PLAN = ".github/research/frontend-evolution-v1/lt4-nearend-protection-v1.json"
RESULT = RESULT_DIRECTORY + "/result.json"
INDEPENDENT = RESULT_DIRECTORY + "/independent-readback.json"
ARCHIVE = RESULT_DIRECTORY + "/archive-readback.json"
CUSTODY = RESULT_DIRECTORY + "/study-custody.json"
READER = RESULT_DIRECTORY + "/independent-readback.py"
SCOPE_TEST = TEST
MODIFIED = (REGISTRY, SCOPE, TEST)
NEW_PATHS = frozenset((
    "tests/validation/frontend_evolution/prepare_lt4_development_source.py",
    SOURCE_RESULT, SOURCE_READBACK, SOURCE_DIRECTORY + "/README.zh-CN.md",
    "tests/validation/frontend_evolution/lt4_nearend_protect.c",
    "tests/validation/frontend_evolution/lt4_nearend_study.py", PLAN,
    RESULT, INDEPENDENT, ARCHIVE, CUSTODY, READER,
    RESULT_DIRECTORY + "/README.zh-CN.md", HELPER,
))
PATHS = frozenset((*MODIFIED, *NEW_PATHS))
RECORDS = [
  {
    "branch": "research/lt4-development-source-20261129",
    "head_sha": "3c173ae1e39df26c46650312d0964db9544d2769",
    "status": "ACCEPTED",
    "evidence": [
      "issue:986",
      "parent-issue:657:active",
      "source-main:478fc34d1ef86099d4c9a9303d7dea0dbf678690",
      "source-verify:46204485236",
      "source-artifact:15286864493",
      "source-archive-sha256:2cb08ccd9a3144b268e3a0bf301e5890143b070074420bbd254ba10b5e0428ea",
      "source-admission-digest:f77a897bf9681af2c09f57515b99fb2d7ca072dc93371d438e872579e39f801e",
      "source-method-sha256:fb1aad005292b5aac162be98a067a4e7898b6389fb0048b6db7c8d69514f7a1f",
      "source-result:docs/research/frontend-evolution-v1/LT4_DEVELOPMENT_SOURCE_20261129/result.json",
      "source-result-git-blob:d9950a6d9cc1b95a9e91462b6233aeb2965b6796",
      "source-independent-readback-git-blob:1b0459283ad66f1cd292f670555cefb27b981834",
      "decision:retain-development-only-source-and-rights-notices;no-confirmation-or-F05;no-GC-or-promotion"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt4-adaptive-nearend-protection-20261129",
    "head_sha": "889e7ab8835cd6cb88df982aea847a8f6698e86d",
    "status": "REJECTED",
    "evidence": [
      "issue:987",
      "parent-issue:657:active",
      "source-issue:986",
      "source-commit:3c173ae1e39df26c46650312d0964db9544d2769",
      "method-freeze:1ad5f1956cc62d4735581ff47b401c086320a09f",
      "result-publication:889e7ab8835cd6cb88df982aea847a8f6698e86d",
      "candidate-c-sha256:d021e08bc990e2b9d1d956bbb0689567b55ed89b75b75792e26d4ab6e7952467",
      "result-sha256:a1ca5157549a2656ea26d8d1ec3c2dcdf87234e2945b66f55a01ac3868f22d7c",
      "decision:CANDIDATE_REJECTED_BY_FIXED_GUARDS_NO_PROMOTION;no-GC"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt4-nearend-rejected-frozen-20261129",
    "head_sha": "889e7ab8835cd6cb88df982aea847a8f6698e86d",
    "status": "REJECTED",
    "evidence": [
      "issue:987",
      "parent-issue:657:active",
      "alias-of:research/lt4-adaptive-nearend-protection-20261129",
      "result-publication:889e7ab8835cd6cb88df982aea847a8f6698e86d",
      "result:docs/research/frontend-evolution-v1/LT4_NEAREND_PROTECTION_20261129/result.json",
      "result-sha256:a1ca5157549a2656ea26d8d1ec3c2dcdf87234e2945b66f55a01ac3868f22d7c",
      "independent-readback-sha256:af0efa227f0f592325cb697180fd99c13b5f3974defa86b93908cf0df0bc0f20",
      "archive-sha256:ab40876c9d5777734cbe53ac9928ba9e83d2e472a75dee0204d6d30879041f13",
      "decision:retain-rejected-result-and-ancestors;no-GC-or-promotion"
    ],
    "gc_eligible": false,
    "auto_gc": false
  }
]
AFTER_BLOBS = {
  "tests/validation/frontend_evolution/prepare_lt4_development_source.py": "0bd056e00d573c2015b5828587baf54674acbfbe",
  "docs/research/frontend-evolution-v1/LT4_DEVELOPMENT_SOURCE_20261129/result.json": "d9950a6d9cc1b95a9e91462b6233aeb2965b6796",
  "docs/research/frontend-evolution-v1/LT4_DEVELOPMENT_SOURCE_20261129/independent-readback.json": "1b0459283ad66f1cd292f670555cefb27b981834",
  "docs/research/frontend-evolution-v1/LT4_DEVELOPMENT_SOURCE_20261129/README.zh-CN.md": "6589b433b10bb6fbcf5fcc9ca060a7fd8d8d0722",
  "tests/validation/frontend_evolution/lt4_nearend_protect.c": "b6ca827a74f52f107f3840c695ee34d0504f01ca",
  "tests/validation/frontend_evolution/lt4_nearend_study.py": "ee371474e8478016e850224bef28b088a159ae78",
  ".github/research/frontend-evolution-v1/lt4-nearend-protection-v1.json": "f4261448007b5f686d69b8d66ca5eb7bdd66f029",
  "docs/research/frontend-evolution-v1/LT4_NEAREND_PROTECTION_20261129/result.json": "a3e656fb97aa50dd5eb136a3ca48262f65555ea2",
  "docs/research/frontend-evolution-v1/LT4_NEAREND_PROTECTION_20261129/independent-readback.json": "6b45ace68da0ba3197f08ef95f3a217b53420c2c",
  "docs/research/frontend-evolution-v1/LT4_NEAREND_PROTECTION_20261129/archive-readback.json": "23ea147995e2496098eefab5113dbce4f1fd6224",
  "docs/research/frontend-evolution-v1/LT4_NEAREND_PROTECTION_20261129/study-custody.json": "f806a8b3cfd6e09b03db02391329c265c0d67fb2",
  "docs/research/frontend-evolution-v1/LT4_NEAREND_PROTECTION_20261129/independent-readback.py": "0e6b38744904cbcf626c728ab10a4f8e6b0af35d",
  "docs/research/frontend-evolution-v1/LT4_NEAREND_PROTECTION_20261129/README.zh-CN.md": "f863e41be63760af4b063be6688e3d9465ce59fc",
  ".github/research/evidence-index.json": "9d4b84ba9ddb61b773bf796bb93cd0a9d76e1e42",
  "tests/validation/frontend_evolution/webrtc_aec3_selection_scope.py": "804cd7b1e0513085c4177d267a8e62c616bef9b0",
  "tests/validation/frontend_evolution/test_webrtc_aec3_selection_scope.py": "0c1605811e3de9d601c4622b1abd4a5585a2686e"
}
RESULT_SHA256 = "a1ca5157549a2656ea26d8d1ec3c2dcdf87234e2945b66f55a01ac3868f22d7c"
INDEPENDENT_SHA256 = "af0efa227f0f592325cb697180fd99c13b5f3974defa86b93908cf0df0bc0f20"
ARCHIVE_SHA256 = "ab40876c9d5777734cbe53ac9928ba9e83d2e472a75dee0204d6d30879041f13"
SOURCE_ARCHIVE_SHA256 = "2cb08ccd9a3144b268e3a0bf301e5890143b070074420bbd254ba10b5e0428ea"
SOURCE_ADMISSION = "f77a897bf9681af2c09f57515b99fb2d7ca072dc93371d438e872579e39f801e"


def need(ok, reason):
    if not ok:
        raise ValueError("LT4_DELIVERY_" + reason)


def git_blob(data: bytes) -> str:
    return hashlib.sha1(("blob " + str(len(data)) + "\0").encode() + data).hexdigest()


def expected_registry(git_bytes):
    frozen = git_bytes(BASE, REGISTRY)
    data = json.loads(frozen)
    need(len(data["records"]) == 91, "REGISTRY_BASE_CARDINALITY")
    existing = {row["branch"] for row in data["records"]}
    need(all(row["branch"] not in existing for row in RECORDS), "REGISTRY_DUPLICATE")
    suffix = b"\n  ]\n}\n"
    need(frozen.endswith(suffix), "REGISTRY_LAYOUT")
    addition = ",\n".join("\n".join("    " + line for line in
                                  json.dumps(row, indent=2, ensure_ascii=False).splitlines())
                           for row in RECORDS).encode()
    result = frozen[:-len(suffix)] + b",\n" + addition + suffix
    data["records"].extend(RECORDS)
    need(json.loads(result) == data, "REGISTRY_HISTORY_MUTATED")
    return result


def historical_registry_view(data: bytes, git_bytes) -> bytes:
    branches = {row["branch"].encode() for row in RECORDS}
    if not any(branch in data for branch in branches):
        return data
    need(data == expected_registry(git_bytes), "REGISTRY_UNKNOWN_OR_MUTATED")
    return git_bytes(BASE, REGISTRY)


def claims(changes: dict) -> bool:
    if any(path in NEW_PATHS for path in changes):
        return True
    if REGISTRY in changes:
        return any(row["branch"].encode() in value
                   for row in RECORDS for value in changes[REGISTRY] if value is not None)
    return False


def validate_results(root: Path) -> None:
    source = json.loads((root / SOURCE_RESULT).read_text())
    source_readback = json.loads((root / SOURCE_READBACK).read_text())
    plan = json.loads((root / PLAN).read_text())
    result = json.loads((root / RESULT).read_text())
    independent = json.loads((root / INDEPENDENT).read_text())
    archive = json.loads((root / ARCHIVE).read_text())
    custody = json.loads((root / CUSTODY).read_text())
    need(source["status"] == "PASS_FIXED_DEVELOPMENT_SOURCE_ONLY"
         and source["source_admission_digest"] == SOURCE_ADMISSION
         and source["source_zip_sha256"] == "350b3b2d1f270bc52eccdae2ee590de1a1b5f80447805637570bed000cd5efb2"
         and source["speakers"] == [1673, 1919, 1988, 1993]
         and source["speaker_disjoint_from_F07"] is True
         and source["globally_unseen_or_blind"] is False
         and source["previously_used_for_spatial_development"] is True
         and source["decode_calls"] == 16 and source["windows"] == 4
         and source["confirmation_audio_reads"] == source["f05_audio_reads"] == 0
         and source["new_native_dsp_calls"] == source["new_acoustic_scores"] == 0
         and source["training_runs"] == source["candidate_searches"] == 0
         and source["promotion_allowed"] is False, "SOURCE_ROLE_OR_ADMISSION")
    need(source_readback["status"] == "PASS_INDEPENDENT_DEVELOPMENT_SUBSET_AND_ARCHIVE_READBACK"
         and source_readback["archive_sha256"] == SOURCE_ARCHIVE_SHA256
         and source_readback["original_flac_files"] == 16
         and source_readback["selected_file_count"] == 41
         and source_readback["archive_members"] == 45
         and source_readback["full_pcm_frames"] == 2152720
         and source_readback["full_pcm_seconds"] == 134.545
         and source_readback["confirmation_audio_reads"] == source_readback["f05_audio_reads"] == 0
         and source_readback["new_decode_calls_in_readback"] == source_readback["new_native_dsp_calls"] == 0
         and source_readback["globally_unseen_or_blind"] is False
         and source_readback["promotion_allowed"] is False, "SOURCE_READBACK")
    need(plan["experiment_id"] == "LT4-CAUSAL-DUAL-REFERENCE-NLMS-POSTFILTER-V1"
         and plan["source_commit"] == "3c173ae1e39df26c46650312d0964db9544d2769"
         and plan["speaker_pairs"] == [[1673, 1919], [1988, 1993]]
         and plan["budget"] == {"aec3_speech_calls": 4, "postfilter_streams": 4,
                                "capture_seconds": 64, "wall_seconds": 120,
                                "retries": 0, "parameter_searches": 0}
         and all(value is False for value in plan["authority"].values())
         and plan["sha256"]["c"] == "d021e08bc990e2b9d1d956bbb0689567b55ed89b75b75792e26d4ab6e7952467"
         and plan["sha256"]["harness"] == "ae681e001b0294235f72530f8881de9d67feecd1dec0fe0abf45a8b8ce6169de"
         and plan["sha256"]["protector_binary"] == "52492cb7ebd80b9cad964e1a5d2ca77efc72679ba21c995583d12b229236be5f",
         "FROZEN_PLAN")
    need(result["decision"] == "CANDIDATE_REJECTED_BY_FIXED_GUARDS_NO_PROMOTION"
         and len(result["rows"]) == 4
         and result["candidate_calls"] == result["speech_calls"] == 4
         and result["capture_seconds"] == 64
         and result["retries"] == result["parameter_searches"] == 0
         and result["promotion_allowed"] is False
         and result["physical_target_measurement"] is False
         and result["independent_blind"] is False, "RESULT_DISPOSITION")
    for row in result["rows"]:
        need(row["guards_pass"] is False
             and row["delta"]["near_si_sdr_db"] == 0
             and row["delta"]["endpoints"] == 0
             and min(row["delta"]["far_attenuation_db"]) < -0.5
             and row["protector_stats"]["clips"] == 0
             and row["protector_stats"]["changed"] > 0, "FIXED_GUARD_RESULT")
    need(any(row["delta"]["double_si_sdr_db"] < 0.5 for row in result["rows"]),
         "PRIMARY_GUARD_NOT_RECORDED")
    need(hashlib.sha256((root / RESULT).read_bytes()).hexdigest() == RESULT_SHA256
         and independent["status"] == "PASS_INDEPENDENT_BYTE_AND_METRIC_READBACK_NO_NEW_DSP"
         and independent["result_sha256"] == RESULT_SHA256
         and independent["source_archive_sha256"] == SOURCE_ARCHIVE_SHA256
         and independent["metric_scalar_comparisons"] == 88
         and independent["frame_receipts_checked"] == 6400
         and independent["raw_files_rehashed"] == 56
         and independent["source_files_rehashed"] == 44
         and independent["maximum_absolute_metric_difference"] <= 5e-14
         and independent["new_native_calls"] == independent["new_speech_calls"] == 0
         and independent["promotion_allowed"] is False
         and hashlib.sha256((root / INDEPENDENT).read_bytes()).hexdigest() == INDEPENDENT_SHA256,
         "INDEPENDENT_READBACK")
    need(archive["status"] == "PASS_ALL_ARCHIVE_MEMBERS"
         and archive["archive_bytes"] == 27871851
         and archive["archive_sha256"] == ARCHIVE_SHA256
         and archive["regular_members"] == 75
         and archive["new_native_calls"] == 0
         and archive["promotion_allowed"] is False
         and hashlib.sha256((root / ARCHIVE).read_bytes()).hexdigest() == "f720914ede9c70fc1ca7595971fd78274329c3d9ad8a762d6a05341939682307",
         "ARCHIVE_READBACK")
    need(custody["status"] == "SEALED_RESEARCH_ONLY"
         and custody["source_issue"] == 986 and custody["study_issue"] == 987
         and custody["source_revision"] == "3c173ae1e39df26c46650312d0964db9544d2769"
         and custody["method_commit"] == "1ad5f1956cc62d4735581ff47b401c086320a09f"
         and custody["result_sha256"] == RESULT_SHA256
         and custody["readback_sha256"] == INDEPENDENT_SHA256
         and custody["new_acoustic_calls"] == 4 and custody["new_aec3_builds"] == 0
         and custody["promotion_allowed"] is False, "CUSTODY")
    need(hashlib.sha256((root / READER).read_bytes()).hexdigest() == custody["independent_reader_sha256"],
         "READER_IDENTITY")


def validate_transition(changes: dict, git_bytes, root: Path) -> None:
    need(set(changes) == PATHS, "EXACT_PATH_SET_REQUIRED")
    for path, (before, after) in changes.items():
        need(type(after) is bytes and after == (root / path).read_bytes(),
             "WORKTREE_OR_DELETION:" + path)
        if path in MODIFIED:
            need(before == git_bytes(BASE, path), "UNREGISTERED_PREDECESSOR:" + path)
        else:
            need(before is None, "PUBLISHED_REWRITE:" + path)
        if path in AFTER_BLOBS:
            need(git_blob(after) == AFTER_BLOBS[path], "REGISTERED_BLOB_MISMATCH:" + path)
        if path == REGISTRY:
            need(after == expected_registry(git_bytes), "CUSTODY_APPEND_CHANGED")
        if path == HELPER:
            text = after.decode("utf-8")
            need("def validate_results(" in text and "def validate_transition(" in text
                 and "def qualify(" in text and "PASS_LT4_DELIVERY_SCOPE_ONLY" in text,
                 "DELIVERY_HELPER_SHAPE")


def qualify(changes: dict, git_bytes, root: Path) -> None:
    validate_transition(changes, git_bytes, root)
    validate_results(root)
    rejected = 0
    for path in sorted(PATHS):
        before, after = changes[path]
        mutations = (
            dict(changes, **{path: (before, after + b"\nmutated\n")}),
            dict(changes, **{path: (before, None)}),
            dict(changes, **{path: (after, before)}),
            {key: value for key, value in changes.items() if key != path},
        )
        for mutation in mutations:
            try:
                validate_transition(mutation, git_bytes, root)
            except ValueError:
                rejected += 1
            else:
                raise ValueError("LT4_DELIVERY_NEGATIVE_ACCEPTED:" + path)
    try:
        validate_transition(dict(changes, **{"src/ap_pipeline.c": (b"old", b"new")}),
                            git_bytes, root)
    except ValueError:
        rejected += 1
    else:
        raise ValueError("LT4_DELIVERY_MIXED_PATH_ACCEPTED")
    subprocess.run([sys.executable, "-B", str(root / SCOPE_TEST)],
                   cwd=root, check=True, timeout=90)
    print("PASS_LT4_DELIVERY_SCOPE_ONLY",
          "negative_cases=" + str(rejected),
          "records=" + str(len(RECORDS)),
          "native_calls=0", "speech_calls=0")

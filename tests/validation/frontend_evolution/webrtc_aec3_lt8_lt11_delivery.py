#!/usr/bin/env python3
"""Exact batch evidence delivery; no DSP or science execution in scope CI."""
from __future__ import annotations
import json
import math
from pathlib import Path
import subprocess
import sys
from webrtc_aec3_lt5_delivery import digest, git_blob, load

BASE = "7992af30c8da8d1b2fe5a908d2c71b57daea9b6b"
REGISTRY = ".github/research/evidence-index.json"
SCOPE = "tests/validation/frontend_evolution/webrtc_aec3_selection_scope.py"
TEST = "tests/validation/frontend_evolution/test_webrtc_aec3_selection_scope.py"
HELPER = "tests/validation/frontend_evolution/webrtc_aec3_lt8_lt11_delivery.py"
MODIFIED = frozenset((REGISTRY, SCOPE, TEST))
AFTER_BLOBS = {
    ".github/research/frontend-evolution-v1/lt8-finite-fir-envelope-v1.json": "8618c51498f419ef16d140d3745ccb10f561bef9",
    "docs/research/frontend-evolution-v1/LT8_FINITE_FIR_ENVELOPE_20261201/README.zh-CN.md": "9662ba5669e88c612aa6dd8a847a47eb8e1addc1",
    "docs/research/frontend-evolution-v1/LT8_FINITE_FIR_ENVELOPE_20261201/archive-readback.json": "509b0a2ae13d87e333359f3c8bfaa8353f7fb01c",
    "docs/research/frontend-evolution-v1/LT8_FINITE_FIR_ENVELOPE_20261201/execution.json": "359234a4c0baecb158df137742c53189becfdfda",
    "docs/research/frontend-evolution-v1/LT8_FINITE_FIR_ENVELOPE_20261201/independent-readback.json": "07e9e9f2f841bdc8457f330b6f8adf3168b1617c",
    "docs/research/frontend-evolution-v1/LT8_FINITE_FIR_ENVELOPE_20261201/result.json": "8294e618ca4700d430482214da80b8bca520fa09",
    "tests/validation/frontend_evolution/lt8_fir_envelope_readback.py": "75a2660c3f34696d6c8255534b25f1b43c0b36f9",
    "tests/validation/frontend_evolution/lt8_fir_envelope_study.py": "8d5ff583dc32a7aa2493d8a9abd52ba77a6bfe5a",
    ".github/research/frontend-evolution-v1/lt9-scope-separated-source-v1.json": "039e5106040f7224a09a762e6cd195a70368014f",
    "docs/research/frontend-evolution-v1/LT9_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_20261201/README.zh-CN.md": "79a14d4f1dd917b5adb85ecb883f58c69fd12762",
    "docs/research/frontend-evolution-v1/LT9_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_20261201/archive-readback.json": "0a84b227ef593eaf6f239702ab82fa7f82652bf0",
    "docs/research/frontend-evolution-v1/LT9_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_20261201/execution.json": "676fc7a4a73fb627da71f94ddc570fa180d613c9",
    "docs/research/frontend-evolution-v1/LT9_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_20261201/independent-readback.json": "59caf3c4642feed19be2ff2c87b17c98891d7b6a",
    "docs/research/frontend-evolution-v1/LT9_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_20261201/result.json": "5c748fe61965b0f4a4a9e087912014c2c524d5db",
    "docs/research/frontend-evolution-v1/LT9_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_20261201/selection.json": "7ef6def4d75e6dbf05f643d266b0ebec0407a944",
    "tests/validation/frontend_evolution/lt9_prepare_source.py": "0cc8f5f40f298492dce6769027a7958fda6f461e",
    "tests/validation/frontend_evolution/lt9_source_readback.py": "a033346d0b31627e31ebd2a5b45cef878d9de910",
    ".github/research/frontend-evolution-v1/lt10-measured-rir-envelope-transfer-v1.json": "30bd132067f56e5cf87628a9aef23a56f4031f48",
    "docs/research/frontend-evolution-v1/LT10_MEASURED_RIR_ENVELOPE_TRANSFER_20261201/README.zh-CN.md": "c5940e65297d561f90e3bbe5559878519801f66f",
    "docs/research/frontend-evolution-v1/LT10_MEASURED_RIR_ENVELOPE_TRANSFER_20261201/archive-readback.json": "7abe41d7f43c139545297a7695bda79f01b2c47f",
    "docs/research/frontend-evolution-v1/LT10_MEASURED_RIR_ENVELOPE_TRANSFER_20261201/execution.json": "2fd03d27f1968ebfbf8614256cdabc1630f219ef",
    "docs/research/frontend-evolution-v1/LT10_MEASURED_RIR_ENVELOPE_TRANSFER_20261201/independent-readback.json": "39f6ab17f1ae1a5bd3b532c66915a5f9945ed366",
    "docs/research/frontend-evolution-v1/LT10_MEASURED_RIR_ENVELOPE_TRANSFER_20261201/public-summary.json": "7dd0eb6357b113d6158ccfd23f497bf5d771727f",
    "docs/research/frontend-evolution-v1/LT10_MEASURED_RIR_ENVELOPE_TRANSFER_20261201/result.json": "8340a3be25f5abc6eebaed9f4c29a5c56d9ed70c",
    "tests/validation/frontend_evolution/lt10_rir_envelope.py": "accdab7e5d56e2dee3ca9cda55f5a91c50ff75a4",
    "tests/validation/frontend_evolution/lt10_rir_envelope_readback.py": "e09e18131802287ef3d2c875391f548a7e379124",
    ".github/research/frontend-evolution-v1/lt11-envelope-lease-invalidation-v1.json": "67245cc1d5c8e3da4443f3c6730caac1119fed26",
    "docs/research/frontend-evolution-v1/LT11_SYNTHETIC_ENVELOPE_LEASE_20261201/README.zh-CN.md": "c64db9aa31ebd10948db1556e9669a57eb40cbf9",
    "docs/research/frontend-evolution-v1/LT11_SYNTHETIC_ENVELOPE_LEASE_20261201/archive-readback.json": "bb54d8ef8a0008bc849d2f1d63bbbe7c0063e7f0",
    "docs/research/frontend-evolution-v1/LT11_SYNTHETIC_ENVELOPE_LEASE_20261201/execution.json": "4707d3c28b1d30b3cc6d4ff5f44249c016b1ffa6",
    "docs/research/frontend-evolution-v1/LT11_SYNTHETIC_ENVELOPE_LEASE_20261201/independent-readback.json": "a35a8ea25b8e2d4f1f9f08eaaca06e85afd6eb34",
    "docs/research/frontend-evolution-v1/LT11_SYNTHETIC_ENVELOPE_LEASE_20261201/result.json": "a692f256916c7ef634445d78ad4a9d462bb94b70",
    "tests/validation/frontend_evolution/lt11_fixture.py": "294aa93f7fbee790ed5a31f3c97ef17b0cb4da37",
    "tests/validation/frontend_evolution/lt11_lease.c": "30a5f2ecf080d5bee5ed7425747eb05d3bd0e8c5",
    "tests/validation/frontend_evolution/lt11_lease_readback.py": "15c2dbcb3f495a8d4c6b98fa209887c128d5bab4",
    "tests/validation/frontend_evolution/lt11_lease_test.py": "2de4ba7a1a8825c6fe303619a602c68414e945e8",
    ".github/research/evidence-index.json": "a0ffca46807628fe884c188405acdd8e9e55c849",
    "tests/validation/frontend_evolution/webrtc_aec3_selection_scope.py": "c5c9739b9349e292ba00f38d2eb499b8d51b4162",
    "tests/validation/frontend_evolution/test_webrtc_aec3_selection_scope.py": "0eee1b3804018eab4aaaf8dbd34de9995d1b47c7"
}
NEW_PATHS = (frozenset(AFTER_BLOBS) - MODIFIED) | {HELPER}
PATHS = NEW_PATHS | MODIFIED
STAGES = json.loads(r'''[
  {
    "n": 8,
    "issue": 995,
    "method": "def70e085c13696798ed228f9932b6760ed1aeb0",
    "publication": "d92f177508883c809355361a0a551b9aadf602ab",
    "mref": "research/lt8-fir-envelope-frozen-20261201",
    "pref": "research/lt8-fir-envelope-result-20261201",
    "directory": "docs/research/frontend-evolution-v1/LT8_FINITE_FIR_ENVELOPE_20261201/",
    "plan": ".github/research/frontend-evolution-v1/lt8-finite-fir-envelope-v1.json",
    "result": "e67e3bda3abfa87484d8038091776e21fc742bf7a487dcb657d55e84ac96e17a",
    "receipt": "5ad0b3547ee2919d6fc17957f609f2b56f6744aa38041b06cc2670924edbb9ef",
    "archive": "17e55cd3d208f4cd538de3f9710d5a76ecff2c9a3147c3284309dc064671ed12",
    "bytes": 124018,
    "members": 9,
    "files": 8,
    "decision": "FINITE_MODEL_ENVELOPE_ONLY_NO_PHYSICAL_CERTIFICATE_NO_RESTORATION_NO_PROMOTION"
  },
  {
    "n": 9,
    "issue": 996,
    "method": "47c34afb171508e3e933abb5f820ff87771f9bcc",
    "publication": "afaa9434ab6aa05a89ec46daf73a120da0506eb6",
    "mref": "research/lt9-source-frozen-20261201",
    "pref": "research/lt9-source-result-20261201",
    "directory": "docs/research/frontend-evolution-v1/LT9_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_20261201/",
    "plan": ".github/research/frontend-evolution-v1/lt9-scope-separated-source-v1.json",
    "result": "809cf0a80244ecf318b14fad40a798aae3191c342e742e4d2e1d31f28d494c26",
    "receipt": "710d26d7b61ca2b2586c8e4a46b4c3e32c87d47b4b49a270dbb2f6eff308ae8b",
    "archive": "9be49fc9812c8146a2e7ccc3a33b7985d0c2e6166cbad216112c8cf39f8b9980",
    "bytes": 8778254,
    "members": 51,
    "files": 9,
    "decision": "PASS_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_ONLY"
  },
  {
    "n": 10,
    "issue": 998,
    "method": "ba67c2a5231139756b349f846c6efbadbbe84696",
    "publication": "0c463f343eeea6a1d42b4bffbbbb74a54aeb7949",
    "mref": "research/lt10-rir-envelope-frozen-20261201",
    "pref": "research/lt10-rir-envelope-result-20261201",
    "directory": "docs/research/frontend-evolution-v1/LT10_MEASURED_RIR_ENVELOPE_TRANSFER_20261201/",
    "plan": ".github/research/frontend-evolution-v1/lt10-measured-rir-envelope-transfer-v1.json",
    "result": "05bf37882e91611eb4db3af00a3cd5fce5c0e53a64537dfb41fb18c1fad339b7",
    "receipt": "cca14eb09f07cb7023823aa11874e3d2d6f11edcb962a0be174089caa75470e5",
    "archive": "52438c6b3ee39d93559a4e878d9daafa0c4f8d5aa3edace731a982ba767e7961",
    "bytes": 1183620,
    "members": 18,
    "files": 9,
    "decision": "DESCRIPTIVE_MEASURED_RIR_ENVELOPE_TRANSFER_ONLY_NO_PHYSICAL_CERTIFICATE_NO_PROMOTION"
  },
  {
    "n": 11,
    "issue": 999,
    "method": "d5a7e40d3084c267c7b033edd2d74f3c75c51cec",
    "publication": "f7a1ddba37530977602cf76d5305a98a48531033",
    "mref": "research/lt11-envelope-lease-frozen-20261201",
    "pref": "research/lt11-envelope-lease-result-20261201",
    "directory": "docs/research/frontend-evolution-v1/LT11_SYNTHETIC_ENVELOPE_LEASE_20261201/",
    "plan": ".github/research/frontend-evolution-v1/lt11-envelope-lease-invalidation-v1.json",
    "result": "b43bbf80509db6579c48f6a819ed0f1d24ce8727462c771b46c8df392f2cd94f",
    "receipt": "0e74ae4727e2257766ecc52de0aa273ae9d8e8839ccc3a852597cc269ba775bf",
    "archive": "8a7864e9190a322af8490dafccce16f5031e3cac0708aa3d15aa8ab8280b1091",
    "bytes": 107392,
    "members": 15,
    "files": 10,
    "decision": "SYNTHETIC_LEASE_INVALIDATION_CONTRACT_ONLY_NO_RESTORATION_NO_PROMOTION"
  }
]''')
RECORDS = json.loads(r'''[
  {
    "branch": "research/lt8-fir-envelope-frozen-20261201",
    "head_sha": "def70e085c13696798ed228f9932b6760ed1aeb0",
    "status": "ACCEPTED",
    "evidence": [
      "issue:995",
      "parent-issue:657:active",
      "method-freeze:def70e085c13696798ed228f9932b6760ed1aeb0",
      "result-publication:d92f177508883c809355361a0a551b9aadf602ab",
      "decision:retain-frozen-bounded-research-method;no-GC-or-promotion"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt8-fir-envelope-result-20261201",
    "head_sha": "d92f177508883c809355361a0a551b9aadf602ab",
    "status": "ACCEPTED",
    "evidence": [
      "issue:995",
      "parent-issue:657:active",
      "method-freeze:def70e085c13696798ed228f9932b6760ed1aeb0",
      "result-publication:d92f177508883c809355361a0a551b9aadf602ab",
      "result-sha256:e67e3bda3abfa87484d8038091776e21fc742bf7a487dcb657d55e84ac96e17a",
      "independent-readback-sha256:5ad0b3547ee2919d6fc17957f609f2b56f6744aa38041b06cc2670924edbb9ef",
      "archive-sha256:17e55cd3d208f4cd538de3f9710d5a76ecff2c9a3147c3284309dc064671ed12",
      "decision:FINITE_MODEL_ENVELOPE_ONLY_NO_PHYSICAL_CERTIFICATE_NO_RESTORATION_NO_PROMOTION;no-GC"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt9-source-frozen-20261201",
    "head_sha": "47c34afb171508e3e933abb5f820ff87771f9bcc",
    "status": "ACCEPTED",
    "evidence": [
      "issue:996",
      "parent-issue:657:active",
      "method-freeze:47c34afb171508e3e933abb5f820ff87771f9bcc",
      "result-publication:afaa9434ab6aa05a89ec46daf73a120da0506eb6",
      "decision:retain-frozen-bounded-research-method;no-GC-or-promotion"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt9-source-result-20261201",
    "head_sha": "afaa9434ab6aa05a89ec46daf73a120da0506eb6",
    "status": "ACCEPTED",
    "evidence": [
      "issue:996",
      "parent-issue:657:active",
      "method-freeze:47c34afb171508e3e933abb5f820ff87771f9bcc",
      "result-publication:afaa9434ab6aa05a89ec46daf73a120da0506eb6",
      "result-sha256:809cf0a80244ecf318b14fad40a798aae3191c342e742e4d2e1d31f28d494c26",
      "independent-readback-sha256:710d26d7b61ca2b2586c8e4a46b4c3e32c87d47b4b49a270dbb2f6eff308ae8b",
      "archive-sha256:9be49fc9812c8146a2e7ccc3a33b7985d0c2e6166cbad216112c8cf39f8b9980",
      "decision:PASS_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_ONLY;no-GC"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt10-rir-envelope-frozen-20261201",
    "head_sha": "ba67c2a5231139756b349f846c6efbadbbe84696",
    "status": "ACCEPTED",
    "evidence": [
      "issue:998",
      "parent-issue:657:active",
      "method-freeze:ba67c2a5231139756b349f846c6efbadbbe84696",
      "result-publication:0c463f343eeea6a1d42b4bffbbbb74a54aeb7949",
      "decision:retain-frozen-bounded-research-method;no-GC-or-promotion"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt10-rir-envelope-result-20261201",
    "head_sha": "0c463f343eeea6a1d42b4bffbbbb74a54aeb7949",
    "status": "ACCEPTED",
    "evidence": [
      "issue:998",
      "parent-issue:657:active",
      "method-freeze:ba67c2a5231139756b349f846c6efbadbbe84696",
      "result-publication:0c463f343eeea6a1d42b4bffbbbb74a54aeb7949",
      "result-sha256:05bf37882e91611eb4db3af00a3cd5fce5c0e53a64537dfb41fb18c1fad339b7",
      "independent-readback-sha256:cca14eb09f07cb7023823aa11874e3d2d6f11edcb962a0be174089caa75470e5",
      "archive-sha256:52438c6b3ee39d93559a4e878d9daafa0c4f8d5aa3edace731a982ba767e7961",
      "decision:DESCRIPTIVE_MEASURED_RIR_ENVELOPE_TRANSFER_ONLY_NO_PHYSICAL_CERTIFICATE_NO_PROMOTION;no-GC"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt11-envelope-lease-frozen-20261201",
    "head_sha": "d5a7e40d3084c267c7b033edd2d74f3c75c51cec",
    "status": "ACCEPTED",
    "evidence": [
      "issue:999",
      "parent-issue:657:active",
      "method-freeze:d5a7e40d3084c267c7b033edd2d74f3c75c51cec",
      "result-publication:f7a1ddba37530977602cf76d5305a98a48531033",
      "decision:retain-frozen-bounded-research-method;no-GC-or-promotion"
    ],
    "gc_eligible": false,
    "auto_gc": false
  },
  {
    "branch": "research/lt11-envelope-lease-result-20261201",
    "head_sha": "f7a1ddba37530977602cf76d5305a98a48531033",
    "status": "ACCEPTED",
    "evidence": [
      "issue:999",
      "parent-issue:657:active",
      "method-freeze:d5a7e40d3084c267c7b033edd2d74f3c75c51cec",
      "result-publication:f7a1ddba37530977602cf76d5305a98a48531033",
      "result-sha256:b43bbf80509db6579c48f6a819ed0f1d24ce8727462c771b46c8df392f2cd94f",
      "independent-readback-sha256:0e74ae4727e2257766ecc52de0aa273ae9d8e8839ccc3a852597cc269ba775bf",
      "archive-sha256:8a7864e9190a322af8490dafccce16f5031e3cac0708aa3d15aa8ab8280b1091",
      "decision:SYNTHETIC_LEASE_INVALIDATION_CONTRACT_ONLY_NO_RESTORATION_NO_PROMOTION;no-GC"
    ],
    "gc_eligible": false,
    "auto_gc": false
  }
]''')


def need(ok, reason):
    if not ok:
        raise ValueError("LT8_LT11_DELIVERY_" + reason)


def expected_registry(git_bytes):
    frozen = git_bytes(BASE, REGISTRY)
    obj = json.loads(frozen)
    need(len(obj["records"]) == 101, "REGISTRY_BASE_CARDINALITY")
    need(not ({x["branch"] for x in obj["records"]} & {x["branch"] for x in RECORDS}), "REGISTRY_DUPLICATE")
    suffix = b"\n  ]\n}\n"
    need(frozen.endswith(suffix), "REGISTRY_LAYOUT")
    addition = ",\n".join("\n".join("    " + line for line in json.dumps(row, indent=2, ensure_ascii=False).splitlines()) for row in RECORDS).encode()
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
    return any(path.startswith(s["directory"]) for s in STAGES)


def claims(changes):
    return any(path in NEW_PATHS or result_path(path) for path in changes) or (
        REGISTRY in changes and any(row["branch"].encode() in v
        for row in RECORDS for v in changes[REGISTRY] if v is not None))


def validate_new_addition(path, before, after, root):
    need(path in NEW_PATHS and before is None and type(after) is bytes, "PUBLISHED_REWRITE:" + path)
    if path in AFTER_BLOBS:
        need(git_blob(after) == AFTER_BLOBS[path], "REGISTERED_BLOB_MISMATCH:" + path)
    else:
        need(path == HELPER and after == (root / HELPER).read_bytes()
             and b"def validate_transition(" in after and b"def qualify(" in after, "HELPER_IDENTITY")


def validate_transition(changes, git_bytes, root):
    need(set(changes) == PATHS and len(PATHS) == 40, "EXACT_PATH_SET_REQUIRED")
    for path, (before, after) in changes.items():
        need(type(after) is bytes and after == (root / path).read_bytes(), "WORKTREE_OR_DELETION:" + path)
        if path in MODIFIED:
            need(before == git_bytes(BASE, path), "UNREGISTERED_PREDECESSOR:" + path)
            need(git_blob(after) == AFTER_BLOBS[path], "REGISTERED_BLOB_MISMATCH:" + path)
        else:
            validate_new_addition(path, before, after, root)
    need(changes[REGISTRY][1] == expected_registry(git_bytes), "CUSTODY_APPEND_CHANGED")


def zero(obj, keys):
    need(all(type(obj[k]) is int and obj[k] == 0 for k in keys), "NONZERO_AUTHORITY_OR_BUDGET")


def common(root, s):
    d = s["directory"]
    p = load(root, s["plan"])
    r, i, e, a = [load(root, d + n) for n in ("result.json","independent-readback.json","execution.json","archive-readback.json")]
    need(digest((root / (d+"result.json")).read_bytes()) == s["result"]
         and digest((root / (d+"independent-readback.json")).read_bytes()) == s["receipt"], "RESULT_READBACK_IDENTITY")
    need(p["issue"] == s["issue"] and p["decision"] == s["decision"]
         and all(x["promotion_allowed"] is False for x in (p,r,i,e,a)), "NO_PROMOTION")
    k = "method" if s["n"] == 10 else "method_commit"
    ik = "frozen_method" if s["n"] == 8 else k
    need(r[k] == i[ik] == e[k] == s["method"] and e["status"] == "PASS"
         and e["result_sha256"] == s["result"]
         and i["producer_result_sha256" if s["n"] == 10 else "result_sha256"] == s["result"]
         and e["independent_sha256" if s["n"] == 10 else "independent_readback_sha256"] == s["receipt"]
         and all(x["returncode"] == 0 for x in e["commands"]), "EXECUTION_IDENTITY")
    need(a["status"] == "PASS_ALL_ARCHIVE_MEMBERS" and a["archive_sha256"] == s["archive"]
         and a["archive_bytes"] == s["bytes"] and a["regular_members"] == s["members"]
         and a["payload_members"] == s["members"]-1 and a["result_sha256"] == s["result"]
         and a["independent_readback_sha256"] == s["receipt"], "ARCHIVE_CUSTODY")
    zero(e, ("retries",))
    if s["n"] != 9:
        need(r["decision"] == s["decision"] and r["physical_certificate"] is False
             and p["physical_certificate"] is False and r["restoration_implemented"] is False, "NO_PHYSICAL_OR_RESTORATION")
        zero(r, ("parameter_searches","retries"))
    sources = p["sources"]
    for row in (sources.values() if isinstance(sources,dict) else sources):
        path = row["path"]
        if "/" not in path:
            path = "tests/validation/frontend_evolution/" + path
        data = (root/path).read_bytes()
        need(digest(data) == row["sha256"], "METHOD_SOURCE_HASH")
        if "git_blob" in row:
            need(git_blob(data) == row["git_blob"], "METHOD_SOURCE_BLOB")
    return p,r,i,e,a


def validate_results(root):
    # Full byte identity for every published method/receipt, in addition to semantic checks.
    for path, sha in AFTER_BLOBS.items():
        if path not in MODIFIED:
            need(git_blob((root/path).read_bytes()) == sha, "FROZEN_BLOB:" + path)
    p,r,i,e,a = common(root,STAGES[0])
    need(r["status"] == "PASS_FINITE_FIR_BOX_ENVELOPE_CONTRACT"
         and r["source_role"] == "PREVIOUSLY_DISCLOSED_DEVELOPMENT_RENDER_ONLY"
         and r["independent_blind"] is False and r["physical_target_measurement"] is False
         and r["component_frames"] == i["frame_rows_checked"] == 3200
         and r["constant_evaluations"] == i["constant_model_checks"] == 60800
         and r["varying_witnesses"] == i["varying_model_checks"] == 3200
         and r["varying_exceeds_fixed_upper"] == i["varying_exceeds_fixed_upper"] == 2161
         and i["exact_fields_checked"] == 38400 and i["status"] == "PASS_INDEPENDENT_DIRECT_DESIGN_READBACK"
         and r["constant_box_violations"] == r["varying_box_violations"] == 0
         and r["frames_sha256"] == i["frames_sha256"] == a["frames_sha256"]
         and r["source_archive_sha256"] == p["source"]["archive_sha256"]
         and r["windows"] == p["source"]["windows"], "LT8_COUNTS_SOURCE")
    rows = r["source_component_summaries"]
    need(len(rows) == 8 and sum(x["varying_exceeds_fixed_upper"] for x in rows) == 2161
         and sum(x["constant_evaluations"] for x in rows) == 60800, "LT8_GROUP_COUNTS")
    w = r["algebraic_witness"]
    need(w["maximum_constant_numerator_energy"] == 4 and w["maximum_varying_numerator_energy"] == 8
         and w["fixed_bound_violated"] is True and e["primary_runs"] == e["independent_readbacks"] == 1, "LT8_NEGATIVE_WITNESS")
    for v in (r,i):
        zero(v, ("confirmation_audio_reads","f05_audio_reads","old_score_reads","new_aec3_calls","new_native_dsp_calls","new_speech_calls"))
    zero(r, ("real_microphone_reads",))

    p,r,i,e,a = common(root,STAGES[1])
    selection = load(root,STAGES[1]["directory"]+"selection.json")
    speakers = [3576,3752,3853,5338]
    role = "DEVELOPMENT_ONLY_SCOPE_SEPARATED_NOT_BLIND"
    need(r["status"] == STAGES[1]["decision"] and i["status"] == "PASS_INDEPENDENT_SOURCE_BYTE_READBACK_NO_CODEC"
         and r["role"] == i["role"] == p["source"]["role"] == selection["role"] == role
         and r["global_unseen_or_blind"] is i["global_unseen_or_blind"] is selection["global_unseen_or_blind"] is False
         and p["acoustic_execution_allowed"] is r["acoustic_execution_allowed"] is e["acoustic_execution_allowed"] is False
         and r["selected_speakers"] == i["speakers"] == selection["speakers"] == speakers
         and r["excluded_speakers"] == p["source"]["known_excluded_speakers"] == selection["excluded"]
         and len(r["excluded_speakers"]) == 24 and not set(speakers)&set(r["excluded_speakers"])
         and sorted(set(selection["all_speakers"])-set(selection["excluded"]))[:4] == speakers
         and selection["flac_member_count"] == 2703, "LT9_SOURCE_ROLE")
    need(r["archive_sha256"] == i["source_archive_sha256"] == p["source"]["original_archive_sha256"]
         and r["selected_flac_count"] == r["decode_calls"] == i["original_flac_files"] == i["full_pcm_md5_checks"] == 16
         and r["full_pcm_frames"] == i["full_pcm_frames"] == 2834160
         and r["window_frames"] == i["window_frames"] == 256000
         and i["windows_reconstructed"] == 4 and i["notice_files"] == 3 and i["explicit_payload_reads"] == 19,
         "LT9_SOURCE_COUNTS")
    need(len(r["source_rows"]) == 16 and sum(x["frames"] for x in r["source_rows"]) == 2834160
         and {x["member"] for x in r["source_rows"]} == set(selection["selected"]) == set(p["source"]["selected_members"])
         and set(r["explicit_payload_reads"]) == set(p["source"]["selected_members"] + p["source"]["notice_paths"]),
         "LT9_ACCESS_MEMBERS")
    need([x["speaker"] for x in r["windows"]] == speakers
         and all(x["frames"] == 64000 and x["crosses_original_utterances"] is False and len(x["spans"]) == 1
                 and x["spans"][0]["source_start"] == 0 and x["spans"][0]["source_end"] == 64000 for x in r["windows"]), "LT9_WINDOWS")
    zero(r, ("confirmation_audio_reads","f05_audio_reads","old_score_reads","speech_inference_calls","new_native_dsp_calls","parameter_searches","retries"))
    zero(i, ("new_codec_calls","new_native_dsp_calls","speech_inference_calls"))
    lt9 = r

    p,r,i,e,a = common(root,STAGES[2])
    need(r["status"] == "PASS_FINITE_DESCRIPTIVE_ENVELOPE_TRANSFER"
         and r["physical_room_count"] == 1 and r["correlated_states"] == 11
         and r["absolute_t0"] == "UNKNOWN" and r["blind"] is r["independent_room"] is False
         and p["reference_state"] == "000000" and p["calibration_states"] == ["000001","000010"] and len(p["transfer_states"]) == 8
         and r["speech_archive_sha256"] == p["speech_archive"]["sha256"] == STAGES[1]["archive"]
         and p["speech_receipt_sha256"] == STAGES[1]["result"]
         and {x["speaker"]:x["sha256"] for x in p["speech_windows"]} == {x["speaker"]:x["sha256"] for x in lt9["windows"]},
         "LT10_SCOPE_LINEAGE")
    need(r["frames"] == i["frame_rows_checked"] == 32000 and r["calibration_frames"] == 6400 and r["transfer_frames"] == 25600
         and r["calibration_violations"] == 0 and r["transfer_violations"] == 2 and r["transfer_coeff_rows_exceeded"] == 16
         and i["coefficient_rows_checked"] == 20 and i["floating_fields_checked"] == 96120
         and 0 <= i["maximum_absolute_difference"] <= 1e-11 and 0 <= i["maximum_scaled_difference"] <= 1e-8
         and i["status"] == "PASS_INDEPENDENT_MIC_DOMAIN_ENVELOPE_READBACK", "LT10_COUNTS")
    coeff = r["coefficient_rows"]
    need(len(coeff) == 20 and all((x["exceed_taps"] == 0 if x["state"] in p["calibration_states"] else x["exceed_taps"] > 0)
                                 for x in coeff), "LT10_COEFFICIENT_WITNESS")
    summary = load(root,STAGES[2]["directory"]+"public-summary.json")
    need(summary["readback"] == i and summary["aggregates"] == r["aggregates"]
         and summary["result_sha256"] == STAGES[2]["result"]
         and summary["raw_frames_sha256"] == r["raw_frames_sha256"] == i["raw_frames_sha256"] == a["raw_frames_sha256"], "LT10_SUMMARY")
    fails = summary["violating_frames"]
    need(len(fails) == 2 and [(x["speaker"],x["state"],x["component"],x["frame"]) for x in fails] ==
         [(5338,"011111","differential",182),(5338,"011111","differential",183)]
         and all(x["violation"] is True and x["actual_energy"] > x["upper_energy"]+1e-12+1e-9*x["upper_energy"]
                 and math.isclose(x["ratio"],x["actual_energy"]/x["upper_energy"],rel_tol=1e-10) for x in fails), "LT10_NEGATIVE_WITNESS")
    zero(r, ("asr_calls","new_aec3_calls","product_dsp_calls"))

    p,r,i,e,a = common(root,STAGES[3])
    expected = {"exhaustive_cases":6561,"exhaustive_steps":32805,"boundary_cases":43,"boundary_steps":120}
    counts = r["counts"]
    need(p["authority"] == "SYNTHETIC_EXTERNAL_CONTEXT_ONLY_NOT_PHYSICAL_ATTESTATION"
         and r["synthetic_authority_only"] is True and p["max_lease_frames"] == 8
         and r["status"] == "PASS_SYNTHETIC_LEASE_INVALIDATION_CONTRACT"
         and i["status"] == "PASS_INDEPENDENT_SYNTHETIC_LEASE_ROW_READBACK_NO_C"
         and all(counts[k] == p["budget"][k] == i["case_counts"][k] == v for k,v in expected.items())
         and counts["nonvalid_nonzero_output"] == counts["locked_epoch_resurrections"] == 0
         and i["row_checks"] == 32925 and i["exact_result_fields_checked"] == 493872
         and counts["status_counts"] == i["status_counts"] == {"0":3,"1":20929,"2":10604,"3":1374,"4":15}
         and r["raw_sha256"] == i["raw_sha256"] and r["library_sha256"] == e["library_sha256"]
         and e["compile_calls"] == e["harness_calls"] == e["independent_readbacks"] == 1, "LT11_CONTRACT")
    zero(r, ("real_audio_reads","new_native_dsp_calls","new_aec3_calls"))
    zero(i, ("new_c_calls","real_audio_reads","new_native_dsp_calls"))


def qualify(changes, git_bytes, root: Path):
    validate_transition(changes, git_bytes, root)
    validate_results(root)
    rejected = 0
    for path in sorted(PATHS):
        before, after = changes[path]
        for mutation in (dict(changes, **{path:(before,after+b"\nmutated\n")}),
                         dict(changes, **{path:(before,None)}),
                         dict(changes, **{path:(after,before)}),
                         {k:v for k,v in changes.items() if k != path}):
            try:
                validate_transition(mutation,git_bytes,root)
            except ValueError:
                rejected += 1
            else:
                raise ValueError("LT_BATCH_NEGATIVE_ACCEPTED:" + path)
    try:
        validate_transition(dict(changes, **{"src/ap_pipeline.c":(b"old",b"new")}),git_bytes,root)
    except ValueError:
        rejected += 1
    else:
        raise ValueError("LT_BATCH_MIXED_PATH_ACCEPTED")
    subprocess.run([sys.executable,"-B",str(root/TEST)],cwd=root,check=True,timeout=120)
    print("PASS_LT8_LT11_BATCH_DELIVERY_SCOPE_ONLY", "negative_cases="+str(rejected),
          "records="+str(len(RECORDS)), "new_c_calls=0", "native_calls=0", "speech_calls=0")

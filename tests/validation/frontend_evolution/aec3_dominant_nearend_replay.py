#!/usr/bin/env python3
"""Frozen-input replay of the source-default AEC3 mono dominant-nearend detector.

Diagnostic only: no native execution, scoring targets, DSP counterfactual,
training, F05 reserved material, thresholds search or production promotion.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import tarfile
import types
import zipfile

EXPERIMENT = "F07-LT3-DOMINANT-NEAREND-RESIDUAL-SOURCE-REPLAY-V1"
ARCHIVE_SHA = "7069cabd592baefe6df7ff06b7499124afbb4390e7598a2eea917386d0fda0f9"
ARCHIVE_BYTES = 95738949
TRACE_SHA = "108028c34a74f8980978e1564104daed63f95f829b8c1c50e68e04a8effe8f33"
READER_SHA = "e504534cc25386c2b5294335e9fe858499b76ad6dfa47198f307b3b06b510d59"
ENGINEERING_SHA = "1a3ea980cbba85ac4a926b4286bba51c959b901feb011001ee5b217d8ac9edbb"
SOURCE_ROOT = "pristine/source/webrtc/"
AEC = "modules/audio_processing/aec3/"
SOURCES = {
    SOURCE_ROOT + AEC + "dominant_nearend_detector.cc": "ef170b20dac78f5349bf3fd0f3bd447c9e3df6c36125cabc2e763db105558b42",
    SOURCE_ROOT + AEC + "dominant_nearend_detector.h": "698bda11b9565fec27791819db67f4905721d19de0b3b6d1ca2dbe1f293b3ca6",
    SOURCE_ROOT + AEC + "suppression_gain.cc": "bba99e9b032da1d63f2691d56ce3666656bc37baabef30a08406f25ea99b627c",
    SOURCE_ROOT + AEC + "echo_remover.cc": "c17b624242ab5f2bfce16a0324fae81d22e175f2e7761b150b5ed665974bb4da",
    SOURCE_ROOT + "api/audio/echo_canceller3_config.h": "6b94c6061644f3d55365dd79e6c26534296efd66b11b25f6d291338364429e75",
    SOURCE_ROOT + AEC + "echo_canceller3.cc": "233174aa7938030c84746ca4644f4b4d47007e7d51f27da79413513ed4824502",
    SOURCE_ROOT + "system_wrappers/source/field_trial.cc": "2e88d245fe184be0531a4c7b111d67707e51a66ea9f12945cf64e48b9cc5d992",
    "source-change/modified/tests/validation/frontend_evolution/webrtc_aec3_runner.cc": "06e2d365c725a55bab9d50036a3ae1420a16921356addac834ce81735d08fe32",
}
BLOCKS = 4000
SUPPORT = (1525, 1976)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def member(t, name, limit):
    rows = [m for m in t.getmembers() if m.name == name]
    require(len(rows) == 1 and rows[0].isfile() and 0 < rows[0].size <= limit,
            "missing, duplicate, nonregular or oversized member: " + name)
    return t.extractfile(rows[0]).read()


def f32(value):
    value = struct.unpack("<f", struct.pack("<f", value))[0]
    require(math.isfinite(value), "nonfinite binary32 arithmetic")
    return value


def energy(words):
    require(type(words) is list and len(words) == 65, "65 spectrum words required")
    total = 0.0
    for bits in words[1:16]:
        require(type(bits) is int and 0 <= bits <= 0xffffffff, "invalid spectrum word")
        value = struct.unpack("<f", struct.pack("<I", bits))[0]
        require(math.isfinite(value) and value >= 0.0, "invalid power spectrum")
        total = f32(total + value)
    return total


def step(near, echo, noise, trigger, hold):
    # Exact source-default order, with binary32 products and strict inequalities.
    # use_during_initial_phase=true; one capture channel, bins [1,16).
    onset = echo < f32(0.25 * near) and near > f32(30.0 * noise)
    if onset:
        trigger += 1
        if trigger >= 12:
            hold = 50
            trigger = 12
    else:
        trigger = max(0, trigger - 1)
    exit_echo = echo > f32(10.0 * near) and echo > f32(30.0 * noise)
    if exit_echo:
        hold = 0
    hold = max(0, hold - 1)
    return trigger, hold, onset, exit_echo


def replay(rows, echo_field):
    require(echo_field in ("unbounded_residual_power", "residual_power"), "one declared switch only")
    states = []
    trigger = hold = 0
    for row in rows:
        near = energy(row["nearend_spectrum"])
        echo = energy(row[echo_field])
        noise = energy(row["cng_noise_spectrum"])
        trigger, hold, onset, exit_echo = step(near, echo, noise, trigger, hold)
        states.append({"active": hold > 0, "trigger": trigger, "hold": hold,
                       "onset_condition": onset, "exit_condition": exit_echo,
                       "near": near, "echo": echo, "noise": noise})
    return states


def counts(rows):
    return {"blocks": len(rows), "active": sum(r["active"] for r in rows),
            "onset_condition": sum(r["onset_condition"] for r in rows),
            "exit_condition": sum(r["exit_condition"] for r in rows),
            "max_trigger": max(r["trigger"] for r in rows)}


def run(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == ARCHIVE_BYTES,
            "wrong frozen LT2 archive")
    with path.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == ARCHIVE_SHA, "archive digest mismatch")
    with tarfile.open(path, "r:gz") as t:
        trace = member(t, "gain-observe/stderr.log", 64 * 1024 * 1024)
        parser = member(t, "readers/engineering.py", 65536)
        engineering = member(t, "retained-engineering/lt2-corrected-engineering.zip", 64 * 1024 * 1024)
    require(sha(trace) == TRACE_SHA and sha(parser) == READER_SHA and sha(engineering) == ENGINEERING_SHA,
            "frozen trace/reader/source identity mismatch")
    with zipfile.ZipFile(io.BytesIO(engineering)) as z:
        name = "webrtc-aec3-selection-engineering-bundle.tar.gz"
        require(z.namelist().count(name) == 1 and z.getinfo(name).file_size <= 64 * 1024 * 1024,
                "unexpected engineering bundle")
        with tarfile.open(fileobj=io.BytesIO(z.read(name)), mode="r:gz") as t:
            for name, digest in SOURCES.items():
                require(sha(member(t, name, 128 * 1024)) == digest, "pinned source drift: " + name)
    # Reuse the exact sealed, previously independently reviewed trace parser.
    reader = types.ModuleType("frozen_lt2_engineering_reader")
    exec(compile(parser, "frozen_lt2_engineering_reader.py", "exec"), reader.__dict__)
    old, rows, _ = reader.traces(trace, BLOCKS, "gain-observe")
    baseline = replay(rows, "unbounded_residual_power")
    mismatch = [i for i, row in enumerate(baseline) if row["active"] != old[i]["dominant_nearend_after_gain"]]
    result = {"experiment_id": EXPERIMENT, "archive_sha256": ARCHIVE_SHA,
              "trace_sha256": TRACE_SHA, "reader_sha256": READER_SHA, "source_hashes": SOURCES,
              "primary_support": list(SUPPORT), "baseline_mismatch_indices": mismatch,
              "baseline_all": counts(baseline), "baseline_primary": counts(baseline[slice(*SUPPORT)]),
              "data_role": "DISCLOSED_DEVELOPMENT_TRACE_ONLY_NOT_INDEPENDENT",
              "native_calls": 0, "speech_calls": 0, "threshold_searches": 0,
              "promotion_allowed": False, "full_dsp_counterfactual": False,
              "feedback_recomputed": False, "candidate": None}
    if mismatch:
        result["decision"] = "BASELINE_DETECTOR_REPLAY_MISMATCH_STOP"
        return result
    candidate = replay(rows, "residual_power")
    changed = [i for i, (a, b) in enumerate(zip(baseline, candidate)) if a["active"] != b["active"]]
    primary = [i for i in changed if SUPPORT[0] <= i < SUPPORT[1]]
    result["candidate"] = {"echo_field": "residual_power", "all": counts(candidate),
                           "primary": counts(candidate[slice(*SUPPORT)]),
                           "changed_indices": changed, "primary_changed_indices": primary,
                           "new_active_indices": [i for i in changed if candidate[i]["active"]],
                           "lost_active_indices": [i for i in changed if baseline[i]["active"]]}
    result["decision"] = ("FROZEN_INPUT_STATE_SENSITIVITY_ONLY_NO_PROMOTION" if primary else
                          "NO_PRIMARY_STATE_CHANGE_ON_FROZEN_INPUT_NO_PROMOTION")
    return result


def self_test():
    trigger = hold = 0
    for i in range(12):
        trigger, hold, _, _ = step(100.0, 0.0, 1.0, trigger, hold)
        require((hold > 0) == (i == 11), "trigger boundary")
    require((trigger, hold) == (12, 49), "hold boundary")
    require(step(100.0, 25.0, 1.0, 0, 0)[2] is False, "strict ENR equality")
    require(step(30.0, 0.0, 1.0, 0, 0)[2] is False, "strict SNR equality")
    require(step(100.0, 1001.0, 1.0, 12, 49)[1] == 0, "early exit")
    require(step(100.0, 1000.0, 1.0, 12, 49)[1] == 48, "strict exit equality")
    require(energy([0x3f800000] * 65) == 15.0, "exact low-band bins")
    for words in ([0] * 64, [0x7fc00000] * 65, [0xbf800000] * 65, [True] * 65):
        try:
            energy(words)
        except ValueError:
            continue
        raise ValueError("invalid spectrum accepted")
    print("PASS_DETECTOR_REPLAY_SELF_TEST_NO_DSP")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--self-test", action="store_true")
    args = p.parse_args()
    self_test()
    if args.self_test:
        require(args.archive is None and args.output is None, "self-test cannot execute archived replay")
    else:
        require(args.archive is not None and args.output is not None and not args.output.exists(), "fresh result required")
        # Reserve output before calculation. Any failure is terminal under this identity.
        with args.output.open("x", encoding="utf-8") as output:
            try:
                value = run(args.archive)
            except Exception as error:
                value = {"experiment_id": EXPERIMENT, "decision": "REPLAY_FAILED_CLOSED",
                         "error": str(error), "promotion_allowed": False, "native_calls": 0}
                json.dump(value, output, indent=2, sort_keys=True, allow_nan=False)
                output.write("\n")
                raise
            json.dump(value, output, indent=2, sort_keys=True, allow_nan=False)
            output.write("\n")

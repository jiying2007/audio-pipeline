#!/usr/bin/env python3
"""LT6 fixed synthetic-only causal render-subspace observability reference.

This is not a detector or postfilter. No input labels, target signal, or future
samples enter the observer. A completed block's fit is used in the next block.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct

RATE = 16000
FRAME = 160
LAGS = (0, 32, 64, 96, 128, 160, 192, 224)
K = len(LAGS)
RING = 256
PIVOT_REL = 1e-12
N = 8 * FRAME
ONSET = 4 * FRAME
CASES = ("modeled_far", "common_near", "unmodeled_far", "coherent_near_alias",
         "differential_near", "silent_render", "rank_deficient")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def fit(gram, cross):
    """Two RHS, one normalized partial-pivot elimination; abstain at rank loss."""
    scale = max(gram[i][i] for i in range(K))
    if scale == 0:
        return None
    a = [[float(v) / scale for v in gram[i]] + [float(cross[i][c]) / scale for c in range(2)]
         for i in range(K)]
    for j in range(K):
        p = max(range(j, K), key=lambda i: abs(a[i][j]))
        if abs(a[p][j]) <= PIVOT_REL:
            return None
        a[j], a[p] = a[p], a[j]
        z = a[j][j]
        for k in range(j, K + 2):
            a[j][k] /= z
        for i in range(K):
            if i == j:
                continue
            z = a[i][j]
            for k in range(j, K + 2):
                a[i][k] -= z * a[j][k]
    w = tuple(tuple(a[j][K+c] for j in range(K)) for c in range(2))
    need(all(math.isfinite(v) for channel in w for v in channel), "nonfinite fit")
    return w


class Observer:
    """Bounded state. Output is a frame receipt, never modified audio."""
    def __init__(self):
        self.history = [0] * RING
        self.samples = 0
        self.prior = None
        self.prior_frame = None
        self.reset_frame()

    def reset_frame(self):
        self.gram = [[0] * K for _ in range(K)]
        self.cross = [[0, 0] for _ in range(K)]
        self.render_energy = 0
        self.mic_energy = [0, 0]
        self.err_energy = [0.0, 0.0]
        self.common = 0.0
        self.differential = 0.0
        self.position = 0

    def push(self, render, mic0, mic1):
        need(len(render) == len(mic0) == len(mic1), "input length mismatch")
        need(all(type(v) is int and -32768 <= v <= 32767
                 for channel in (render, mic0, mic1) for v in channel), "invalid S16")
        receipts = []
        for r, m0, m1 in zip(render, mic0, mic1):
            p = self.samples % RING
            self.history[p] = r
            x = [self.history[(p-d) % RING] for d in LAGS]
            self.render_energy += r*r
            self.mic_energy[0] += m0*m0
            self.mic_energy[1] += m1*m1
            for i, xi in enumerate(x):
                self.cross[i][0] += xi*m0
                self.cross[i][1] += xi*m1
                for j in range(i, K):
                    self.gram[i][j] += xi*x[j]
            if self.prior is not None:
                e0 = m0 - sum(a*b for a, b in zip(x, self.prior[0]))
                e1 = m1 - sum(a*b for a, b in zip(x, self.prior[1]))
                self.err_energy[0] += e0*e0
                self.err_energy[1] += e1*e1
                self.common += ((e0+e1)*0.5)**2
                self.differential += ((e0-e1)*0.5)**2
            self.samples += 1
            self.position += 1
            if self.position == FRAME:
                receipts.append(self.finish_frame())
        return receipts

    def finish_frame(self):
        i = self.samples // FRAME - 1
        exposure = sum(self.gram[k][k] for k in range(K))
        status = ("NO_RENDER_REFERENCE" if exposure == 0 else
                  "NO_PRIOR_FIT" if self.prior is None else "OBSERVED")
        observed = status == "OBSERVED"
        if observed:
            need(self.prior_frame == i-1, "noncausal fit identity")
        for j in range(K):
            for k in range(j):
                self.gram[j][k] = self.gram[k][j]
        nxt = fit(self.gram, self.cross)
        receipt = {
            "frame": i, "sample_range": [i*FRAME, (i+1)*FRAME],
            "status": status, "fit_source_frame": self.prior_frame if observed else None,
            "render_energy": self.render_energy, "basis_energy": exposure,
            "mic_energy": self.mic_energy.copy(),
            "residual_energy": self.err_energy.copy() if observed else None,
            "common_energy": self.common if observed else None,
            "differential_energy": self.differential if observed else None,
            "next_fit_valid": nxt is not None,
        }
        self.prior = nxt
        self.prior_frame = i if nxt is not None else None
        self.reset_frame()
        return receipt


def seq(seed, amplitude):
    """Explicit unsigned xorshift32; samples are multiples of eight."""
    s = seed
    out = []
    for _ in range(N):
        s ^= (s << 13) & 0xffffffff
        s ^= s >> 17
        s ^= (s << 5) & 0xffffffff
        s &= 0xffffffff
        out.append(8 * ((s % (amplitude // 4)) - amplitude // 8))
    return out


def fixtures():
    r = seq(0x6d2b79f5, 4096)
    near = seq(0x9e3779b9, 1024)
    def lag(n, d):
        return r[n-d] if n >= d else 0
    e0 = [lag(n,32)//2 + lag(n,96)//4 for n in range(N)]
    e1 = [lag(n,32)//4 - lag(n,128)//8 for n in range(N)]
    independent = [near[n] if n >= ONSET else 0 for n in range(N)]
    unmodelled = [lag(n,47)//4 if n >= ONSET else 0 for n in range(N)]
    def combine(a, b, sign=1):
        return [x + sign*y for x, y in zip(a,b)]
    # Truth describes only the fixture interpretation. It is never passed to Observer.
    a0 = combine(e0, unmodelled)
    a1 = combine(e1, unmodelled)
    return {
        "modeled_far": (r, e0, e1, "in-basis echo only"),
        "common_near": (r, combine(e0,independent), combine(e1,independent), "in-basis echo plus independent common near"),
        "unmodeled_far": (r, a0, a1, "in-basis echo plus lag-47 echo, no near"),
        "coherent_near_alias": (r, a0.copy(), a1.copy(), "in-basis echo plus render-coherent common near, no lag-47 echo"),
        "differential_near": (r, combine(e0,independent), combine(e1,independent,-1), "in-basis echo plus independent differential near"),
        "silent_render": ([0]*N, near.copy(), near.copy(), "no render; independent near"),
        "rank_deficient": ([1024]*N, [512]*N, [256]*N, "constant render and constant mics"),
    }, independent, unmodelled


def input_digest(channels):
    h = hashlib.sha256()
    for values in zip(*channels):
        h.update(struct.pack('<hhh', *values))
    return h.hexdigest()


def observe(channels, cuts):
    o = Observer()
    result = []
    start = 0
    for count in cuts:
        result.extend(o.push(*(c[start:start+count] for c in channels)))
        start += count
    need(start == N and o.samples == N and o.position == 0, "capture length")
    return result


def approx(a, b):
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def run(method, source_sha):
    data, independent, unmodelled = fixtures()
    need(tuple(data) == CASES, "fixture order")
    cases = []
    checks = []
    def check(name, ok):
        checks.append({"name": name, "pass": bool(ok)})
        need(ok, name)
    cuts = [1, 159, 13, 211, 7, 319, 160, 410]
    need(sum(cuts) == N, "irregular partition")
    for name in CASES:
        r,m0,m1,truth = data[name]
        channels = (r,m0,m1)
        full = observe(channels, [N])
        split = observe(channels, cuts)
        check(name + ":chunk_parity", full == split)
        check(name + ":frame_continuity", len(full) == 8 and all(
            row["frame"] == i and row["sample_range"] == [i*FRAME,(i+1)*FRAME] for i,row in enumerate(full)))
        check(name + ":prior_only", all(row["fit_source_frame"] == row["frame"]-1
              for row in full if row["status"] == "OBSERVED"))
        check(name + ":energy_identity", all(approx(sum(row["residual_energy"]),
              2*(row["common_energy"]+row["differential_energy"])) for row in full if row["status"] == "OBSERVED"))
        changed = tuple(c[:5*FRAME] + [-v for v in c[5*FRAME:]] for c in channels)
        check(name + ":future_prefix", observe(changed, cuts)[:5] == full[:5])
        cases.append({"id": name, "fixture_truth_not_observer_input": truth,
                      "input_sha256": input_digest(channels), "frames": full})
    rows = {case["id"]:case for case in cases}
    def at(name):
        return rows[name]["frames"][4]
    for name in CASES[:5]:
        check(name + ":onset_observed", at(name)["status"] == "OBSERVED" and at(name)["fit_source_frame"] == 3)
    energy_independent = sum(v*v for v in independent[ONSET:ONSET+FRAME])
    energy_unmodelled = sum(v*v for v in unmodelled[ONSET:ONSET+FRAME])
    f = at("modeled_far")
    check("modeled_far:represented_exact", max(f["residual_energy"]) <= 1e-12)
    f = at("common_near")
    check("common_near:known_common_energy", approx(f["common_energy"],energy_independent) and f["differential_energy"] <= 1e-12 and energy_independent > 0)
    f = at("differential_near")
    check("differential_near:known_differential_energy", approx(f["differential_energy"],energy_independent) and f["common_energy"] <= 1e-12)
    f = at("unmodeled_far")
    check("unmodeled_far:known_echo_residual", approx(f["common_energy"],energy_unmodelled) and f["differential_energy"] <= 1e-12 and energy_unmodelled > 0)
    a,b = rows["unmodeled_far"],rows["coherent_near_alias"]
    check("ambiguity:byte_identical_observables", a["input_sha256"] == b["input_sha256"] and data[a["id"]][:3] == data[b["id"]][:3])
    check("ambiguity:all_receipts_identical_distinct_truth", a["frames"] == b["frames"] and a["fixture_truth_not_observer_input"] != b["fixture_truth_not_observer_input"])
    check("silence:abstain", all(row["status"] == "NO_RENDER_REFERENCE" and row["residual_energy"] is None and not row["next_fit_valid"] for row in rows["silent_render"]["frames"]))
    check("rank:abstain_after_full_constant_history", all(row["status"] == "NO_PRIOR_FIT" and row["residual_energy"] is None and not row["next_fit_valid"] for row in rows["rank_deficient"]["frames"][3:]))
    for name, args in (("length", ([0],[0],[])), ("boolean",([True],[0],[0])),
                       ("float",([0.0],[0],[0])), ("nonfinite",([float('nan')],[0],[0])),
                       ("range",([32768],[0],[0]))):
        o = Observer()
        try:
            o.push(*args)
        except ValueError:
            check("invalid:"+name, o.samples == 0 and o.position == 0)
        else:
            check("invalid:"+name, False)
    o = Observer()
    check("partial_frame_no_receipt", o.push([0]*159,[0]*159,[0]*159) == [] and o.position == 159)
    check("partial_frame_completion", len(o.push([0],[0],[0])) == 1 and o.position == 0)
    return {"status":"PASS_SYNTHETIC_CONTRACT_WITH_IDENTIFIABILITY_COUNTEREXAMPLE",
            "decision":"OBSERVABILITY_LIMIT_WITNESS_ONLY_NO_RESTORATION_NO_PROMOTION",
            "method_commit":method,"observer_sha256":source_sha,"rate_hz":RATE,"frame_samples":FRAME,
            "lags_samples":list(LAGS),"pivot_relative":PIVOT_REL,"cases":cases,
            "fixture_cases":len(CASES),"distinct_observable_streams":len({c["input_sha256"] for c in cases}),
            "synthetic_stream_replays":3*len(CASES),"frames_per_stream":N//FRAME,"checks":checks,
            "checks_passed":sum(c["pass"] for c in checks),"fixed_onset_frame":4,
            "known_independent_onset_energy_s16_squared":energy_independent,
            "known_unmodeled_echo_onset_energy_s16_squared":energy_unmodelled,
            "new_speech_calls":0,"new_native_dsp_calls":0,"real_audio_reads":0,
            "parameter_searches":0,"retries":0,"promotion_allowed":False,
            "physical_target_measurement":False,"restoration_implemented":False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--method', required=True)
    parser.add_argument('--expected-source-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    a = parser.parse_args()
    actual = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    need(re.fullmatch(r'[0-9a-f]{40}', a.method) is not None, "method identity")
    need(actual == a.expected_source_sha256, "source identity")
    need(not a.output.exists(), "fresh output")
    a.output.mkdir(parents=True)
    try:
        result = run(a.method, actual)
        with (a.output/'result.json').open('x') as f:
            json.dump(result,f,indent=2,sort_keys=True,allow_nan=False)
            f.write('\n')
    except Exception as e:
        with (a.output/'failure.json').open('x') as f:
            json.dump({"status":"FAILED_CLOSED","reason":str(e),"method_commit":a.method,
                       "observer_sha256":actual,"promotion_allowed":False},f,indent=2,sort_keys=True)
            f.write('\n')
        raise

if __name__ == '__main__':
    main()

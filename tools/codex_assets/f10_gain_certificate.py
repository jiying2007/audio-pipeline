"""FE-F10-235. Verify positive combinations of exact per-hop error slopes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from f10_freeze_projection import replay
from f10_reference_gain import IDS, RATE, REFERENCE, cases, paired, signals


def units(samples):
    result = []
    for word in np.asarray(samples, dtype="=f4").view("=u4").tolist():
        exponent = (word >> 23) & 255
        fraction = word & 0x7fffff
        if exponent == 255:
            raise ValueError("nonfinite input")
        value = ((8388608+fraction) << (exponent-1)) if exponent else fraction
        result.append(-value if word >> 31 else value)
    return result


def coefficients(raw, mix, x):
    a, b = [], []
    for u, v, w in zip(raw, mix, x):
        r = [j-i-k for i, j, k in zip(units(u[0]), units(v[0]), units(w))]
        q = [j-i for i, j in zip(units(u[1]), units(v[1]))]
        a.append(-2*sum(i*j for i, j in zip(r, q)))
        b.append(sum(j*j for j in q))
    return dict(a=a, b=b)


def certificate(matrix):
    # Use powers of two for normalization so all witness weights stay integral.
    bits = [max(abs(v).bit_length() for v in row) for row in matrix]
    width = max(bits)
    weights = [0]*len(matrix)
    def verify():
        totals = [sum(w*r[j] for w, r in zip(weights, matrix)) for j in range(5)]
        if min(totals) > 0:
            return dict(terms=[[i, w] for i, w in enumerate(weights) if w], totals=totals)
    for i, row in enumerate(matrix):
        if min(row) > 0:
            weights[i] = 1
            return verify()
    scaled = np.array([[v/(1 << b) for v in row] for row, b in zip(matrix, bits)])
    balance = np.zeros(5)
    for _ in range(5000):
        price = np.exp(-.25*(balance-balance.min()))
        i = int(np.argmax(scaled @ price))
        weights[i] += 1 << (width-bits[i])
        balance += scaled[i]
        if balance.min() > 0:
            proof = verify()
            if proof:
                return proof
    return None


def evaluate(probe, dry_run):
    programs = [probe, Path(str(probe)+"san")]
    if [hashlib.sha256(p.read_bytes()).hexdigest() for p in programs] != ["f37e8207cf38fe454fb4cae28020d70d1198d2ecfc1c7d4528490491a6d967c7","6da59a0b74d044a05dbf4f874dedffcf0c6f4b4d4406f7d3804a2f77b8c8a801"]:
        raise ValueError("probe drift")
    if units([0, -1, 1, 2.**-149]) != [0, -(1 << 149), 1 << 149, 1]:
        raise ValueError("binary units")
    if not certificate([[1, 1, 0, 0, 0], [0, 0, 1, 1, 1]]) or certificate([[-1]*5]):
        raise ValueError("certificate test")
    def pinned(n, digest):
        buf = REFERENCE.with_name(f"FE_F10_{n}.results.json").read_bytes()
        if hashlib.sha256(buf).hexdigest() != digest:
            raise ValueError("evidence drift")
        return json.loads(buf)["development"]
    prior = pinned(234, "57cb7c086e401ef4643c6b47c7f374e3a2d383e1693dd2a24e68df638289b0ad")["rows"]
    frozen = pinned(232, "b3727e9ce1ced83a70b4258b3755ae54e68b0504ea83e2aad002b58a32764a2c")
    recovery = dict(weak=frozen["weak"]["rows"], early=frozen["early"]["rows"])
    data = json.loads(REFERENCE.with_name("FE_F10_08.results.json").read_text())
    keys = {(r["case"], r["channel"], r["frames"]): r["input_sha256"] for r in data["stress"]["rows"]}
    weak = signals("weak")[2][32000:32800].reshape(5, 160)
    x = weak/32768.
    jobs = []
    for case, _, mic, ref in cases(IDS):
        start = int((case["window_sec"][0]-.5)*RATE)
        region = slice(start, start+64000)
        for ch in (0, 1):
            original = np.column_stack((mic[region, ch].reshape(-1, 160),
                                        ref[region].reshape(-1, 160))).astype(np.int16)
            raw = original.tobytes()
            for n in (1, 2, 3):
                key = (case["case"], ch, n)
                if hashlib.sha256(raw).hexdigest() != keys[key]:
                    raise ValueError("original input")
                mix = original.astype(float)
                mix[200+n:205+n, :160] += weak
                old = recovery["weak"][len(jobs)]
                if list(key) != old["key"] or hashlib.sha256(mix.astype(np.int16).tobytes()).hexdigest() != old["mix"]:
                    raise ValueError("recovery input drift")
                times = np.arange(32000-160*n, 32000+800)/RATE
                chirp = np.rint(.25*(3000*np.sin(2*np.pi*(211*times+13*times**2))))
                if not np.array_equal(chirp[-800:], weak.ravel()):
                    raise ValueError("phase mismatch")
                mix[200:200+n, :160] += chirp[:-800].reshape(n, 160)
                if hashlib.sha256(mix.astype(np.int16).tobytes()).hexdigest() != recovery["early"][len(jobs)]["mix"]:
                    raise ValueError("early onset input drift")
                pre = np.arange(32000-160*(n+10), 32000-160*n)/RATE
                mix[190:200, :160] += np.rint(750*np.sin(2*np.pi*(211*pre+13*pre**2))).reshape(10, 160)
                if not np.array_equal(mix, mix.astype(np.int16)):
                    raise ValueError("PCM range")
                jobs.append((key, raw, mix.astype(np.int16).tobytes()))
    if len(jobs) != 48:
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(jobs))

    for p in programs:
        replay(p, bytes(255999), 1, 2)
        replay(p, bytes(256001), 1, 2)

    def trial(job):
        i, (key, raw, mix) = job
        if prior[i]["key"] != list(key) or hashlib.sha256(mix).hexdigest() != prior[i]["mix"]:
            raise ValueError("input order")
        case, ch, n = key
        outputs = []
        for data in (raw, mix):
            buf = replay(probe, data, n)
            if case == IDS[0] and ch == 0 and replay(programs[1], data, n) != buf:
                raise ValueError("sanitizer")
            t = np.frombuffer(buf, "=f4").reshape(5, 400, 3, 160)
            if not np.isfinite(t).all() or (t[:, :, 0]-t[:, :, 1]).tobytes() != t[:, :, 2].tobytes():
                raise ValueError("trace reconstruction")
            outputs.append(t[:, 200+n:205+n].copy())
        result = dict(key=key)
        for label, arm in (("single", 2), ("double", 4)):
            u, v = [t[arm] for t in outputs]
            for field, k in (("baseline", 0), ("candidate", 2)):
                if paired(v[:, k].astype(float)-u[:, k], x) != prior[i][field][label]:
                    raise ValueError("paired drift")
            result[label] = coefficients(u, v, x)
        return result
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(trial, enumerate(jobs)))
    summary = {}
    for label in ("single", "double"):
        matrix = [r[label]["a"] for r in results]
        summary[label] = dict(proof=certificate(matrix),
                              nonnegative=sum(min(r)>=0 and max(r)>0 for r in matrix))
    # Preserve exact integer evidence across JSON readers using binary64 numbers.
    for label in summary:
        proof = summary[label]["proof"]
        if proof:
            proof["totals"] = list(map(str, proof["totals"]))
            proof["terms"] = [[i, str(w)] for i, w in proof["terms"]]
        for row in results:
            for k in ("a", "b"):
                row[label][k] = list(map(str, row[label][k]))
    return dict(met=all(v["proof"] is not None for v in summary.values()),
                summary=summary, rows=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("probe", type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))

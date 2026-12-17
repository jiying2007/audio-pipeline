"""FE-F10-16: observe two VAD timelines and verify the unchanged primary stream."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from pre_gain import ROW, signal, compare

OLD = Path(__file__).resolve().parents[3]/"docs/research/frontend-evolution-v1/FE_F10_15.results.json"


def audit(rows):
    if rows.shape != (800, 9) or not np.isfinite(rows).all():
        raise ValueError("bad trace")
    rms, peak, noise, upstream, hold, prob, active, updated, tail = rows.T
    if (np.any(noise <= 0) or not np.array_equal(updated[:-1], noise[1:])
            or not np.array_equal(tail[:-1], hold[1:]) or hold[0] != 0):
        raise ValueError("state mismatch")
    ratio = 20*np.log10((rms+1e-7)/(noise+1e-7))
    crest = 20*np.log10((peak+1e-7)/(rms+1e-7))
    local = np.clip((ratio-2)/12, 0, 1)
    guard = (upstream > .55) & (local > .15)
    raw = np.where(~guard & (crest > 12), np.minimum(local, .30), local)
    expected = raw + .40*np.maximum(upstream-raw, 0.)
    new = np.where(prob >= np.float32(.50), 8, np.where(prob > np.float32(.35),
                   np.maximum(6, hold), np.maximum(hold-1, 0)))
    if (not np.allclose(prob, expected, atol=2e-6, rtol=0) or
            not np.array_equal(new, tail) or not np.array_equal(active, new > 0)):
        raise ValueError("probability or hangover mismatch")
    return local


def summarize(trace, y):
    post, pre = trace[:, 0], trace[:, 1]
    local = audit(post)
    audit(pre)
    if not np.array_equal(post[:, 3], pre[:, 3]):
        raise ValueError("upstream mismatch")
    hit, shadow = post[:, 6].astype(bool), pre[:, 6].astype(bool)
    stats = compare(y, hit, shadow)
    before, after = stats.pop("off"), stats.pop("on")
    groups = {}
    for name, mask in (("hit", y & hit), ("miss", y & ~hit), ("fp", ~y & hit)):
        if not mask.any():
            groups[name] = {"frames": 0}
            continue
        a, b = post[mask], pre[mask]
        groups[name] = dict(frames=len(a), local_low=int((local[mask] <= .15).sum()),
                            upstream_high=int((a[:, 3] > .55).sum()),
                            upstream_alone=int((.4*a[:, 3] > .35).sum()),
                            shadow_active=int(b[:, 6].sum()),
                            post_rms=float(np.median(a[:, 0])), pre_rms=float(np.median(b[:, 0])),
                            post_noise=float(np.median(a[:, 2])), pre_noise=float(np.median(b[:, 2])),
                            upstream=float(np.median(a[:, 3])))
    return dict(stats, baseline=before, shadow=after, groups=groups,
                passed=after["f1"] >= .8 and after["recall"] >= max(.6, before["recall"])
                and after["false_positive_rate"] <= min(.4, before["false_positive_rate"]))


def evaluate(mdf, nlms):
    old = json.loads(OLD.read_text())["vad"]["results"]
    results = []
    if len(old) != 64:
        raise ValueError("missing baseline")
    for r in old:
        folder = {"MDF": mdf, "NLMS": nlms}[r["backend"]]
        if "AP_AEC_BACKEND:STRING="+r["backend"] not in (folder/"CMakeCache.txt").read_text().splitlines():
            raise ValueError("wrong backend")
        pcm, y = signal(r["seed"], r["amplitude"], r["noise"])
        if hashlib.sha256(pcm).hexdigest() != r["input_sha256"]:
            raise ValueError("changed input")
        args = [r["profile"], "on"]
        p = subprocess.run([folder/"f10_vad_trace", *args], input=pcm, capture_output=True, check=True)
        if p.stdout != subprocess.check_output([folder/"f10_pre", *args], input=pcm):
            raise ValueError("observation changed output")
        rows = np.frombuffer(p.stdout, ROW).reshape(800)
        trace = np.frombuffer(p.stderr, np.float64).reshape(800, 2, 9)
        if (hashlib.sha256(rows["pcm"].tobytes()).hexdigest() != r["pcm_sha256"]
                or not np.array_equal(rows["metrics"][:, 2:4], trace[:, 0, 6:4:-1])):
            raise ValueError("PCM or VAD mismatch")
        row = summarize(trace, y)
        if row["baseline"] != r["pre"]:
            raise ValueError("baseline drift")
        row.update({k:r[k] for k in ("seed", "amplitude", "backend", "profile", "noise")})
        results.append(row)
    met = all(r["passed"] for r in results) and any(r["lost_fp"] > r["added_fp"] for r in results)
    return dict(results=results, met=met)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mdf", type=Path)
    parser.add_argument("nlms", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.mdf, args.nlms), allow_nan=False))

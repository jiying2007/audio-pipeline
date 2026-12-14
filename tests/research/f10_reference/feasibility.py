"""FE-F10-36. Audit identical observations without fitting a classifier."""
from collections import defaultdict
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from adapt_hold import measure
from phase_analysis import compare, fixed, process, secondary, signals

ROOT = Path(__file__).resolve().parents[3]/"docs/research/frontend-evolution-v1"
DIGESTS = {
    "33": "2bf53dd62a7d6cc228dd4f5ac6f5eea5c1c1dc5111c3c2c1cef24d02034c3817",
    "34": "a34a88ff02a6632759b368f355f0ea22d5b10ebcbc1d1d784bc46930f194014c",
    "35": "82a57941df80519a60c73b5562e958de9d5b64765c04030c80aa855219ac320c",
    "33N": "6063be66cecb1428c7eb4bdaf2f88005d8b6db67632c9c9fd49f0ffc47ee3303"
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(tag, data):
    if sha(data) != DIGESTS[tag]:
        raise ValueError("result drift")
    return json.loads(data)


def check_count(rows, hashes):
    wanted = {(b, p, s, d) for b in ("MDF", "NLMS") for p in ("call", "assistant")
              for s in ("echo", "double", "weak", "tone", "jump", "interference")
              for d in (range(-2, 3) if s in ("weak", "interference") else (0,))}
    actual = {(r["backend"], r["profile"], r["scene"], r["delay"]) for r in rows}
    if actual != wanted or len(rows) != len(wanted) or len(rows) != len(hashes):
        raise ValueError("missing or duplicate case")


def inputs(scene, delay):
    mic, ref, _ = signals(scene)
    right = mic
    if delay:
        echo = signals("echo")[0]
        right = echo+np.pad(mic-echo, 2)[2-delay:2-delay+len(mic)]
    pair = np.column_stack((mic, right, ref))
    if not np.isfinite(pair).all() or abs(pair).max() > 32767:
        raise ValueError("invalid PCM")
    return pair.astype("<i2").tobytes()


def bounds(x, normal):
    result = {}
    for key, start, stop in (("onset", 200, 210), ("late", 300, 399)):
        power = np.mean(x[start*160:stop*160]**2)
        limit = np.sqrt(normal[key]["power"]*10**0.03/power)
        result[key] = dict(projection=normal[key]["projection"], ceiling=limit,
                           headroom=limit-normal[key]["projection"])
    return result


def run(paths):
    docs = {n: checked(n, (ROOT/f"FE_F10_{n}.results.json").read_bytes()) for n in DIGESTS}
    rows = docs["34"]["development"]["rows"]
    hashes = docs["35"]["development"]["hashes"]
    check_count(rows, hashes)
    for func, args in [(checked, ("35", b"{}")), (check_count, (rows[:-1], hashes)),
                       (check_count, (rows[:-1]+rows[:1], hashes))]:
        try:
            func(*args)
        except ValueError:
            continue
        raise ValueError("bad evidence accepted")
    prior = docs["33"]["development"]["rows"]
    negatives = docs["33N"]["rows"]
    if len(prior) != 20 or len(negatives) != 4:
        raise ValueError("prior size")
    groups = defaultdict(list)
    weak = []
    for row, digest in zip(rows, hashes):
        backend, profile, scene, delay = (row[k] for k in ("backend", "profile", "scene", "delay"))
        i = ("MDF", "NLMS").index(backend)
        data, normal, x = fixed(paths[i]/"reference", profile, scene)
        left = np.frombuffer(data, np.float32).reshape(400, 323)
        right = secondary(paths[i], profile, scene, delay) if delay else left[:, 3:163]
        output, count = process(paths[i+2]/"f10_single", np.column_stack((left, right)))
        a, b = (measure(y, x*32768, 0, 1) for y in (normal, output))
        if (sha(output.tobytes()) != digest or count != row["capped"] or
                a != row["normal"] or b != row["candidate"] or compare(scene, a, b) != row["met"]):
            raise ValueError("registered replay changed")
        if delay == 0:
            if scene == "interference":
                before = negatives[2*i+int(profile == "assistant")]
            else:
                before, = [r for r in prior if (r["backend"], r["profile"], r["scene"])
                           == (backend, profile, scene)]
            if any(before[k] != row[k] for k in ("profile", "scene", "normal", "candidate", "met")):
                raise ValueError("equal-delay drift")
        key = backend, profile, inputs(scene, delay)
        groups[key].append((scene, sha(normal.tobytes()), digest, compare(scene, a, a)))
        if not delay and scene == "weak":
            info = bounds(x, a)
            weak.append(dict(backend=backend, profile=profile, **info,
                             excluded=bool(info["late"]["headroom"] < .03)))
    collisions = []
    for (backend, profile, raw), members in groups.items():
        if len(members) == 1:
            continue
        if ({m[0] for m in members} != {"double", "interference"} or
                len({m[1:3] for m in members}) != 1):
            raise ValueError("unexpected collision or unequal output")
        _, _, target = signals("double")
        base, = [r["normal"] for r in rows if (r["backend"], r["profile"], r["scene"])
                 == (backend, profile, "double")]
        collisions.append(dict(backend=backend, profile=profile, input_sha256=sha(raw),
                               baseline_feasible=all(m[3] for m in members),
                               **bounds(target/32768, base)))
    return dict(groups=len(groups), collisions=collisions, hypothetical_weak=weak)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=4, help="MDF33 NLMS33 MDF35 NLMS35")
    print(json.dumps(run(parser.parse_args().paths), allow_nan=False))

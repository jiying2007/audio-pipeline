"""FE-F10-96: compare adjacent 100 ms power windows. Evaluation only."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import two_bursts as replay
from follow_motion import WINDOW


def trace(payload, mid, high):
    frames = np.frombuffer(payload, dtype=np.uint8).reshape(301, 1281)
    if not np.all(frames[:, 0] == 1):
        raise ValueError("inactive")
    channel = frames[:, 1:].copy().view("=f4").reshape(-1, 2)[:, 0]
    padded = np.pad(channel.astype(float), (160, 0))
    hops = np.lib.stride_tricks.sliding_window_view(padded, 320)[::160]
    power = abs(np.fft.rfft(hops*WINDOW))**2

    def mean(band):
        return np.lib.stride_tricks.sliding_window_view(band.sum(1), 10).mean(1)

    q = mean(power[:, 20:68])/mid/np.maximum(1., mean(power[:, 68:150])/high)
    hits = np.flatnonzero((q[10:] > 2.) & (q[10:] > 2*q[:-10]))+19
    return dict(channel=replay.digest(channel), q=q.tolist(), hits=hits.tolist())


def run(program):
    base = replay.evidence("94.results", "ea912e8d833221af4a4d8eb02a5efb486d408d75db8ca6cfff804ed63d8fb700")
    fixed = replay.evidence("95.results", "060c5c7ca382a957e4a96efca647fdc7b9c61dbf93bef318e9ddf75941025b58")["bursts"]
    local = replay.evidence("88.results", "df952fe3edc801d2427f1b536277041a67e0b6bdecc143cf9fb126017c23bc52")
    inputs, channels = {}, {}
    original = replay.play

    def recorded(programs, quiet, mid, high, payload):
        row = trace(payload, mid, high)
        key = hashlib.sha256(payload).hexdigest()
        if key in inputs or channels.setdefault(row["channel"], row) != row:
            raise ValueError("input alias")
        inputs[key] = row["channel"]
        return original(programs, quiet, mid, high, payload)

    replay.play = recorded
    try:
        result = replay.run([program])
    finally:
        replay.play = original
    if result != fixed or len(inputs) != 132:
        raise ValueError("score drift")
    controls, groups = [], []
    for ref in result["controls"]:
        k, lead = ref["case"], ref["present"]
        pool = ([x for x in local["rows"] if x["start"] == 4 and x["kind"] == "mid"
                 and x["scale"] == 1 and x["mode"] == "lag0"] if lead else local["pure"])
        bits = next(x["bits"] for x in pool if x["case"] == k)
        key = inputs[ref["sha256"]]
        q = channels[key]["q"]
        if any((q[i-9] > 2) != bool(int(bits[i], 16) & 1) for i in range(101, 200)):
            raise ValueError("short power drift")
        controls.append(dict(case=k, lead=lead, channel=key))
    for old, new in zip(base["rows"], result["rows"]):
        if old["source"] != new["source"]:
            raise ValueError("pair drift")
        for j, arm in enumerate(new["arms"]):
            before = old["arms"][j]
            if arm["sha256"] != before["sha256"]:
                raise ValueError("payload drift")
            groups.append(dict(case=new["case"], kind=new["kind"], scale=new["scale"],
                               mode=new["mode"], lead=j, channel=inputs[arm["sha256"]],
                               lost=bool(before["delta"] >= -.3 and arm["delta"] < -.3)))
    if len(groups) != 128 or sum(x["lost"] for x in groups) != 12 or len(channels) != 20:
        raise ValueError("coverage")
    return dict(controls=controls, groups=groups, channels=channels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    print(json.dumps(run(parser.parse_args().program), allow_nan=False))

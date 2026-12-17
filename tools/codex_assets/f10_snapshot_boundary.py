"""FE-F10-238. Probe the onset boundary of the older NLMS weight snapshot."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from f10_reference_gain import RATE, REFERENCE, cases, paired, run


def evaluate(base, candidate, dry_run):
    programs = [(p, Path(str(p)+"san")) for p in (base, candidate)]
    expected = ["bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e","60111cf082c9a48a1a83bd99c08b47fd8fbf7c27779b23464599a4d16a145f89","04ccd0f06c9d1a9b0add31936f36a881b7a4d38493d06de77b44821836687c92","47e97415a0440034055efb8f9965e415a1b3f29b9e8b50b848d71385ab5f184a"]
    if [sha256(p.read_bytes()).hexdigest() for arm in programs for p in arm] != expected:
        raise ValueError("binary drift")

    def frozen(n, digest):
        buf = REFERENCE.with_name(f"FE_F10_{n}.results.json").read_bytes()
        if sha256(buf).hexdigest() != digest:
            raise ValueError("historical drift")
        return json.loads(buf)["development"]

    original = frozen(232, "b3727e9ce1ced83a70b4258b3755ae54e68b0504ea83e2aad002b58a32764a2c")
    pre = frozen(234, "57cb7c086e401ef4643c6b47c7f374e3a2d383e1693dd2a24e68df638289b0ad")
    anchors = {190: pre["rows"][2], 200: original["early"]["rows"][2], 203: original["weak"]["rows"][2]}
    (case, _, mic, ref), = cases((3,))
    start = int((case["window_sec"][0]-.5)*RATE)
    region = slice(start, start+64000)
    raw = np.column_stack((mic[region, 0].reshape(-1, 160), ref[region].reshape(-1, 160))).astype("=i2")
    keys = json.loads(REFERENCE.with_name("FE_F10_08.results.json").read_text())["stress"]["rows"]
    if not any((r["case"], r["channel"], r["frames"]) == (3, 0, 3) and
               r["input_sha256"] == sha256(raw.tobytes()).hexdigest() for r in keys):
        raise ValueError("input")
    times = np.arange(32000-43*160, 32800)/RATE
    chirp = np.rint(750*np.sin(2*np.pi*(211*times+13*times**2))).reshape(-1, 160)
    x = chirp[-5:]/32768.
    jobs = []
    for onset in range(160, 204):
        data = raw.astype(float)
        data[onset:208, :160] += chirp[onset-160:]
        if not np.array_equal(data, data.astype("=i2")):
            raise ValueError("range")
        buf = data.astype("=i2").tobytes()
        if onset in anchors and sha256(buf).hexdigest() != anchors[onset]["mix"]:
            raise ValueError("phase")
        jobs.append((onset, buf))
    if dry_run:
        return dict(onsets=len(jobs))

    def render(buf, san):
        outputs = []
        for normal, checked in programs:
            y = run(normal, buf, 3)
            if san and y.tobytes() != run(checked, buf, 3).tobytes():
                raise ValueError("sanitizer")
            outputs.append(y)
        a, b = outputs
        if not np.array_equal(a[[0, 1, 3]], b[[0, 1, 3]]) or not np.array_equal(a[:, 208:], b[:, 208:]):
            raise ValueError("control or late drift")
        return outputs

    clean = render(raw.tobytes(), True)

    def trial(job):
        onset, buf = job
        mixed = render(buf, onset in (160, 175, 176, 203))
        if any(not np.array_equal(a[:, :onset], b[:, :onset]) for a, b in zip(clean, mixed)):
            raise ValueError("prefix")
        row = dict(onset=onset, mix=sha256(buf).hexdigest())
        for label, arm in (("single", 2), ("double", 4)):
            a, b = [y[arm, 203:208] for y in clean]
            u, v = [y[arm, 203:208] for y in mixed]
            old, new = paired(u-a, x), paired(v-b, x)
            if onset in anchors and old != anchors[onset]["baseline"][label]:
                raise ValueError("baseline")
            diff = np.abs((v-b)-(u-a))
            bound = np.spacing(np.abs(np.stack((v, b))).astype("=f4")).astype(float).sum(0)
            row[label] = dict(beyond=int((diff > bound).sum()), maximum=float(diff.max()),
                              error_change=new["error"]-old["error"])
        return row

    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(trial, jobs))
    affected = {k: [r["onset"] for r in rows if r[k]["beyond"]] for k in ("single", "double")}
    return dict(met=all(v and max(v)<176 for v in affected.values()), affected=affected, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))

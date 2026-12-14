"""FE-F10-349. Output correction on a common binary grid."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from f10_window_gain_pairs import IDS, RATE, cases, deviation, digest, paired, read


def run(programs, data, n, arm):
    base, trace, grid, san = [
        subprocess.run([p, str(n)], input=data, capture_output=True, check=True, timeout=15)
        for p in programs]
    if base.stderr or grid.stderr or san.stderr or grid.stdout != san.stdout:
        raise ValueError("sanitizer mismatch")
    a, b, g = [np.frombuffer(p.stdout, "=f4").reshape(5, 400, 160)
               for p in (base, trace, grid)]
    obs = np.frombuffer(trace.stderr, "=f4").reshape(-1, 6)
    offsets = np.arange(448, 640) if arm == 2 else np.arange(767)
    idx = (200+n)*160+offsets
    if (not all(np.isfinite(x).all() for x in (a, b, g, obs))
            or not np.all(obs[:, 0] == arm) or not np.array_equal(obs[:, 1], offsets)
            or a[arm].ravel()[idx].tobytes() != obs[:, 2].tobytes()):
        raise ValueError("trace drift")
    expected = a.copy()
    expected[arm].reshape(-1)[idx] = obs[:, 5]
    if expected.tobytes() != b.tobytes():
        raise ValueError("control drift")
    correction = np.ldexp(np.rint(np.ldexp(obs[:, 3]*obs[:, 4], 23)), -23)
    expected[arm].reshape(-1)[idx] = obs[:, 2]-correction
    if expected.tobytes() != g.tobytes():
        raise ValueError("grid drift")
    return a.astype(float), b.astype(float), g.astype(float), correction.tobytes()


def evaluate(base, trace, grid, pin, dry_run):
    programs = [base, trace, grid, Path(str(grid)+"san")]
    if [digest(p.read_bytes()) for p in programs] != [
            "bf1e6ad3eb668fd84f81c0bb4c0e95c6101094d3595cb041c9902f7c9e3ccf7e",
            "9ccae8db70a23b1b2d6b227c03aa79c2ec2a9caaff59c5137e0b070b581d9b89",
            "18e77c2dd27560de5c7737d754b86b90e7ea109bc4813a30a0d3d95780710540",
            "b40781bfb80058b96a2d3af593abaa83d9126de4ed72fbfb1a1145d75297cc90"]:
        raise ValueError("program drift")
    prior = read(348, pin)["rows"]
    levels = read(347, "0ccc9b61b60c5c32bfda48f659faeadcd24bb4d8aac8e47fed097bb85c18804e")["levels"]
    sources = {case["case"]: (int((case["window_sec"][0]-.5)*RATE), mic, ref)
               for case, _, mic, ref in cases(IDS)}
    rows = []
    for rec in prior:
        level, key, name = rec["percent"], rec["key"], rec["arm"]
        anchor, = [r for r in levels[str(level)]["rows"] if r["key"] == key]
        case, ch, n = key
        arm = {"single": 2, "double": 4}[name]
        start, mic, ref = sources[case]
        w = slice(start, start+64000)
        data = np.column_stack((mic[w, ch].reshape(-1, 160), ref[w].reshape(-1, 160))).astype("=i2")
        end = 200+n
        data[end, 160:] = np.rint(data[end, 160:]*(level/100))
        clean = data.tobytes()
        t = np.arange(32000-160*(end-160), 32800)/RATE
        chirp = np.rint(750*np.sin(2*np.pi*(211*t+13*t**2))).reshape(-1, 160)
        data[160:end+5, :160] += chirp.astype("=i2")
        mix = data.tobytes()
        if digest(clean) != anchor["clean"] or digest(mix) != anchor["mix"]:
            raise ValueError("input drift")
        if dry_run:
            continue
        a, b, g, c = run(programs, clean, n, arm)
        u, v, h, d = run(programs, mix, n, arm)
        if c != d or any(not np.array_equal(y[:, :160], z[:, :160])
                         for y, z in ((a, u), (b, v), (g, h))):
            raise ValueError("correction or prefix drift")
        w = slice(end, end+5)
        x = chirp[-5:]/32768.
        signals = [z[arm, w]-y[arm, w] for y, z in ((a, u), (b, v), (g, h))]
        p, q, r = [paired(z, x) for z in signals]
        scores = [deviation(y[0], y[arm-1], y[arm], slice(end, end+50))["delta_db"]
                  for y in (a, b, g)]
        if (not np.isfinite(scores).all() or scores[:2] != [anchor[name]["base"], anchor[name]["candidate"]]
                or q["error"]-p["error"] != rec["delta"]
                or np.count_nonzero(signals[1]-signals[0]) != rec["changed"]):
            raise ValueError("prior drift")
        diff = np.abs(signals[2]-signals[0])
        bound = np.spacing(np.abs(np.stack((h[arm, w], g[arm, w]))).astype("=f4")).astype(float).sum(0)
        rows.append(dict(percent=level, key=key, arm=name, scores=scores, weak=r,
                         delta=r["error"]-p["error"], changed=int(np.count_nonzero(diff)),
                         beyond=int((diff > bound).sum())))
    if len(prior) != 8:
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(prior))
    changed = sum(r["changed"] for r in rows)
    met = changed < 2108 and all(r["scores"][2] <= r["scores"][1] < r["scores"][0]
                                 and r["delta"] <= 0 and not r["beyond"] for r in rows)
    return dict(met=met, changed=changed, rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "trace", "grid"):
        cli.add_argument(name, type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))

"""GAP-28. Assert frame identities independently of event delivery."""
import argparse
import json
from pathlib import Path
import subprocess

NAMES = ("normal", "silence", "absent", "reset", "late", "timed", "skip", "catchup")


def check(build, backend):
    config = (build/"CMakeCache.txt").read_text().splitlines()
    if "AP_AEC_BACKEND:STRING="+backend not in config:
        raise ValueError("backend mismatch")
    output = subprocess.check_output([build/"f10_render_path"], timeout=45, text=True)
    results = {}
    for line in output.splitlines():
        values = list(map(int, line.split()))
        if len(values) != 9+12*4:
            raise ValueError("frame count")
        mode, delay, missing, boundary, dropped, gap, times, resets, underruns = values[:9]
        if not 0 <= mode < len(NAMES) or delay not in (0, 20):
            raise ValueError("scenario")
        name = NAMES[mode]
        key = f"{name}_{delay}"
        if key in results:
            raise ValueError("duplicate scenario")
        ids, written, far, dt = (values[i::4] for i in range(9, 13))
        lag = 1 if name == "timed" else delay//10
        samples = []
        expected = []
        positions = []
        for frame in range(1, 13):
            if frame == 6 and name == "reset":
                samples.clear()
            if frame == 7 and name == "catchup":
                samples.append(6)
            if frame == 6 and name in ("silence", "absent", "reset", "late"):
                samples.append(0)
            elif frame == 7 and name == "late":
                samples.append(6)
            elif frame != 6 or name not in ("skip", "catchup"):
                samples.append(frame)
            positions.append(160*len(samples))
            expected.append(samples[-1-lag] if len(samples) > lag else 0)
        if ids != expected or written != positions:
            raise ValueError(f"timeline mismatch {key}")
        reset = int(name == "reset")
        null = int(name in ("absent", "late", "reset"))
        if (gap, times, resets, underruns) != (3*reset, 12*int(name == "timed"), reset, lag*(1+reset)):
            raise ValueError(f"counter mismatch {key}")
        if not (0 <= missing <= null and 0 <= boundary <= reset and
                null-missing+reset-boundary <= dropped):
            raise ValueError(f"unaccounted loss {key}")
        results[key] = dict(ids=ids, written=written, far=far, dt=dt, underruns=underruns,
                            gap=gap, times=times, resets=resets,
                            events=dict(missing=missing, boundary=boundary, dropped=dropped))
    if len(results) != 16:
        raise ValueError("incomplete run")
    for d in (0, 20):
        for field in ("ids", "written", "far", "dt"):
            if results[f"silence_{d}"][field] != results[f"absent_{d}"][field]:
                raise ValueError("NULL and silence diverged")
    return results


def buffered(build):
    lines = subprocess.check_output([build/"f10_render_path", "--buffer"],
                                    timeout=45, text=True).splitlines()
    if len(lines) != 12:
        raise ValueError("incomplete buffered pairs")
    rows = {}
    for i, name in enumerate(("on_time", "late_1", "late_2", "expired", "lost", "silence")):
        control, candidate = (list(map(int, s.split())) for s in lines[2*i:2*i+2])
        if len(control) != 57 or len(candidate) != 57 or control[9:] != candidate[9:]:
            raise ValueError("buffer alignment mismatch")
        expected = [0, 0]+list(range(1, 11))
        if i >= 3:
            expected[7] = 0
        if candidate[9::4] != expected or (control[8], candidate[8]) != (2, 0):
            raise ValueError("wrong startup or deadline")
        if control[1] != 20 or candidate[1] or any(candidate[5:8]):
            raise ValueError("unexpected control metadata")
        for fields in (control, candidate):
            if not 0 <= int(i in (3, 4))-fields[2] <= fields[4]:
                raise ValueError("missing event mismatch")
        rows[name] = dict(ids=expected, pcm_equal=True, far=candidate[11::4], dt=candidate[12::4],
                          control_events=control[2:5], buffered_events=candidate[2:5])
    return rows


def evaluate(paths):
    rows = {b: check(p, b) for b, p in zip(("MDF", "NLMS"), paths)}
    for key, r in rows["MDF"].items():
        if any(v != rows["NLMS"][key][k] for k, v in r.items() if k != "events"):
            raise ValueError("backend drift")
    pairs = {b: buffered(p) for b, p in zip(("MDF", "NLMS"), paths)}
    return dict(rows=rows, pairs=pairs, zero_drops=all(not r["events"]["dropped"]
                                         for group in rows.values() for r in group.values()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("builds", nargs=2, type=Path)
    print(json.dumps(evaluate(p.parse_args().builds), allow_nan=False))

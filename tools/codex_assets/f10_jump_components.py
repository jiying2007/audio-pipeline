"""FE-F10-189. Paired development-only decomposition of weak speech after a path jump."""
import argparse
import json
from pathlib import Path

import numpy as np

from f10_jump_power import compare, evidence, measure, packed, pinned, run, signals, wave


def components(mixed, echo, target, stats):
    x = target[48000:63840].reshape(99, 160)/32768
    energy = np.sum(x*x)
    if energy <= 0 or mixed.shape != echo.shape or mixed.shape != (400, 160):
        raise ValueError("invalid paired streams")
    e = echo[301:].astype(float)
    response = mixed[301:].astype(float)-e
    error = response-x
    columns = (e*x, response*x, e*e, error*error, 2*e*error)
    frames = np.column_stack([v.sum(1)/energy for v in columns])
    sums = frames.sum(0)
    if not np.allclose([sums[:2].sum(), sums[2:].sum()],
                       [stats["projection"], stats["relative_error"]], rtol=0, atol=1e-10):
        raise ValueError("decomposition drift")
    return frames, sums


def check():
    x = np.full(64000, 1024.)
    e = np.full((400, 160), 1/32)
    _, sums = components(e/2, e, x, dict(projection=.5, relative_error=.25))
    if not np.allclose(sums, [1, -.5, 1, 2.25, -3]):
        raise ValueError("signed interaction")
    for target in (x, x*0):
        try:
            components(e/2, e, target, dict(projection=0, relative_error=.25))
        except ValueError:
            continue
        raise ValueError("invalid score or silent target accepted")


def evaluate(root, san, dry_run):
    check()
    pinned(root, san, evidence("160.results", "11c0242998e37821f5a81ed50459abed0bf904aa539a4c9c9746b973ace345ac"))
    locked = evidence("158.results", "36c23653da7ca3c4302ac90e3a8ad21f96841a0e4510b7d6ed0e34536389c746")["development"]["rows"]
    cases = [r for r in locked if r["hz"]]
    if len({(r["backend"], r["profile"], r["hz"]) for r in cases}) != 20:
        raise ValueError("coverage")
    if dry_run:
        return dict(pairs=len(cases)*2)
    controls, rows = {}, []
    for r in cases:
        backend, profile, hz = r["backend"], r["profile"], r["hz"]
        exe = root/(backend.lower()+("san" if san else ""))/"f10_stream"
        x = wave(hz)[2]
        for scene in ("echo", "jump"):
            mic, ref, zero = signals(scene)
            key = backend, profile, scene
            if key not in controls:
                raw = packed(mic, ref)
                e = run(exe, profile, raw)
                match, = [v for v in locked if (v["backend"], v["profile"], v["scene"]) == key]
                if measure(e["audio"][:, 3], zero, 0, 1) != match["out"]:
                    raise ValueError("control drift")
                controls[key] = raw[:128000], e
            prefix, e = controls[key]
            data = packed(mic+x, ref)
            y = run(exe, profile, data)
            if data[:128000] != prefix or y[:200].tobytes() != e[:200].tobytes():
                raise ValueError("unpaired prefix")
            scores, parts, frames = [], [], []
            for arm in (0, 3):
                audio = y["audio"][:, arm]
                stats = measure(audio, x, 0, 1)
                f, s = components(audio, e["audio"][:, arm], x, stats["late"])
                scores.append(stats)
                parts.append(s)
                frames.append(f)
            if scene == "echo" and scores[1] != r["out"]:
                raise ValueError("steady score drift")
            delta = parts[1]-parts[0]
            gain = scores[1]["late"]["projection"]-scores[0]["late"]["projection"]
            rows.append(dict(backend=backend, profile=profile, hz=hz, scene=scene,
                             scores=scores, gain=gain, parts=np.array(parts).tolist(),
                             change=delta.tolist(), met=compare("weak", *scores),
                             active=(301+np.flatnonzero(y["active"][301:])).tolist(),
                             frame_change=(frames[1]-frames[0]).tolist()))
    failed = [r for r in rows if r["scene"] == "jump" and r["gain"] < .03]
    below = sum(r["change"][1] < .03 for r in failed)
    if len(rows) != 40 or len(controls) != 8:
        raise ValueError("missing inputs")
    return dict(met=2*below > len(failed), failed=len(failed), below=below,
                columns=["echo_projection", "response_projection", "echo_energy",
                         "response_error", "cross"], rows=rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--san", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))

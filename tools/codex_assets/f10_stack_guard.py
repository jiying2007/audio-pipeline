"""FE-F10-220. Compare full guard traces after stack reuse."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np


def signals():
    rng = np.random.default_rng(220)
    far = rng.integers(-32768, 32768, (400, 2, 160), dtype=np.int16)
    yield "silence", bytes(far.nbytes)
    yield "noise", far.tobytes()
    render = far[:, 1].ravel().astype(float)
    mic = np.zeros_like(render)
    mic[80:] = .35*render[:-80]
    mic[16000:48000] += 170*np.sin(2*np.pi*330*np.arange(32000)/16000)
    yield "weak", np.stack((np.rint(mic).reshape(-1, 160), far[:, 1]), axis=1).astype("=i2").tobytes()


def run(path, mode, data, code=0):
    proc = subprocess.run([path, mode], input=data, capture_output=True, timeout=90)
    if proc.returncode != code or proc.stderr:
        raise ValueError((path, mode, proc.returncode, proc.stderr[:200]))
    return proc.stdout


def evaluate(parent, root, dry_run):
    identity = {}
    def test(backend):
        paths = [base/(backend+suffix)/"f10_stream" for base in (parent, root)
                 for suffix in ("", "san")]
        for i, path in enumerate(paths):
            expected = ("e57df7f496b1b05f7f947628bd8c5ce372255f3fd6d5a3a9ec2b5525fc5c5fc9" if i < 2 else
                        "d77e175c86c506fa4a73d874c11806b1bce31364e41f795a998a0bc8c41f3a04")
            if sha256(path.with_name("direction.c").read_bytes()).hexdigest() != expected:
                raise ValueError("driver drift")
            if i >= 2 and sha256(path.with_name("stack_delay.inc").read_bytes()).hexdigest() != (
                    "bd57c13a3404765c7d3775488f2b2d891ffa912f7de8346a2c82b24119b26921"):
                raise ValueError("delay drift")
            identity[str(path)] = sha256(path.read_bytes()).hexdigest()
            if not dry_run and (run(path, "call", bytes(639), 3) or run(path, "isolation", b"")):
                raise ValueError("invalid length or isolation")
        if dry_run:
            return []
        rows = []
        dtype = [("audio", "=f4", (4, 160)), ("pending", "=f8", 160), ("flag", "=f8")]
        for profile in ("call", "assistant"):
            for name, data in signals():
                control = run(paths[0], profile, data)
                for path in paths[1:]:
                    if run(path, profile, data) != control:
                        raise ValueError((profile, name, path))
                frames = np.frombuffer(control, dtype=dtype)
                if (len(frames) != 400 or not np.isin(frames["flag"], [0, 1]).all()
                        or not np.isfinite(frames["pending"]).all()
                        or not np.isfinite(frames["audio"]).all()):
                    raise ValueError("trace")
                energy = (frames["audio"][:, :2].astype(float)**2).cumsum(axis=2)[:, :, -1]
                limited = int(np.sum(energy[:, 1] > energy[:, 0]*10**.03))
                rows.append(dict(backend=backend, profile=profile, signal=name, limited=limited,
                                 changed=int(frames["flag"].sum()), input=sha256(data).hexdigest(),
                                 output=sha256(control).hexdigest()))
        return rows
    with ThreadPoolExecutor(max_workers=2) as pool:
        groups = list(pool.map(test, ("mdf", "nlms")))
    if dry_run:
        return dict(binaries=len(identity))
    return dict(met=all(0 < sum(r["limited"] for r in g) < 2400 for g in groups),
                binaries=dict(sorted(identity.items())), rows=groups[0]+groups[1])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("parent", "root"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))

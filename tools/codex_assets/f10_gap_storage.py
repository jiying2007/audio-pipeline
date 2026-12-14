"""FE-F10-150. Verify storage-only changes against the exact 148 output hashes."""
import argparse
from pathlib import Path
import json

import numpy as np

from f10_gap_filter import filter_output, packet
from f10_gap_paths import digest, stimulus
from f10_gap_voice import assess, evidence, run


def edge_cases(programs):
    rng = np.random.default_rng(150)
    x = rng.standard_normal((400, 160)).astype("=f4")
    x[2:162] = np.eye(160)
    x[162] = 1
    x[163, ::2], x[163, 1::2] = 1, -1
    x[164] = np.nextafter(np.float32(0), np.float32(1))
    x[165] = -0.
    checks = []
    for flags in (np.ones(400), rng.integers(0, 2, 400), np.zeros(400)):
        raw = packet(x, flags)
        ref = filter_output(programs[0], raw).tobytes()
        if any(filter_output(exe, raw).tobytes() != ref for exe in programs[1:]):
            raise ValueError("edge drift")
        checks.append(digest(ref))
    x[14, -1] = np.nan
    for exe in programs:
        for bad in (raw[:-1], b"\x02"+raw[1:], packet(x, flags)):
            filter_output(exe, bad, 2)
    return checks


def test(root, old, new, dry_run):
    assess(root, False, True)
    rows = evidence("148.results", "3f8a9a05c41272b765914edc109a66a8f3fc47ef2375a34dfe53b61ee6f48c21")["development"]["paths"]
    base = evidence("147.results", "ec7cb6a98649903612c8e8f7a54b0ed3e2d9bfd5c513149e3d948f972890dac0")
    for line in base["binary_sha256"].splitlines():
        sha, path = line.split()
        if digest((old/Path(path).name).read_bytes()) != sha:
            raise ValueError("control identity")
    programs = [folder/name for folder in (old, new) for name in ("gain", "gainsan")]
    hashes = [digest(p.read_bytes()) for p in programs]
    if dry_run:
        return dict(programs=hashes, paths=list(rows))
    edge = edge_cases(programs)
    matched = {}
    for path, group in rows.items():
        count = 0
        for row in group["rows"]:
            flags = np.zeros(400)
            flags[200:200+row["frames"]] = 1
            stream = root/row["backend"].lower()/"f10_stream"
            for scene in ("echo", "weak"):
                data, _ = stimulus(scene, path, row["frames"])
                if digest(data) != row["controls"][scene]["input_sha256"]:
                    raise ValueError("input drift")
                raw = packet(run(stream, row["profile"], data)["audio"][:, 3], flags)
                reference = filter_output(programs[0], raw).tobytes()
                if digest(reference) != row[scene]["sha256"]:
                    raise ValueError("148 drift")
                for exe in programs[2:]:
                    if filter_output(exe, raw).tobytes() != reference:
                        raise ValueError((path, scene, row["frames"]))
                count += 1
        matched[path] = count
    return dict(met=len(matched) == 5 and set(matched.values()) == {48},
                programs=hashes, edge=edge, matched=matched)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "old", "new"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(test(**vars(cli.parse_args()))))

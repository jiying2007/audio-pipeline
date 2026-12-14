"""FE-F10-101: compare a fresh build with the frozen three-path replay."""
import argparse
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import runpy
import sys


def run(root, group):
    root = root.resolve(strict=True)
    here = Path(__file__).resolve().parent
    path = here.parents[2]/"docs/research/frontend-evolution-v1/FE_F10_100.results.json"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != "8a8c986721921793dac23e4e5a0bd6ac59bf733cf3ca078fcca929b5be4e7be2":
        raise ValueError("reference drift")
    fixed = json.loads(raw)
    scripts = dict(gap=("history.py", "ap6-nlms15e", "--variant", "energy"),
                   joint=("stream_check.py", "ap61-mdf/f10_stream", "ap61-nlms/f10_stream",
                          "ap-limit44", "ap6-mdf33", "ap6-nlms33"),
                   motion=("original_replay.py", "f90", "f90san"))
    script, *args = scripts[group]
    prior = {p[5:]: sha for sha, p in (x.split("  ") for x in fixed["binaries"])}
    calls = {}

    def record(event, args):
        if event == "subprocess.Popen":
            exe = Path(args[0]).resolve(strict=True)
            name = str(exe.relative_to(root))
            if name not in calls:
                sha = hashlib.sha256(exe.read_bytes()).hexdigest()
                calls[name] = dict(sha256=sha, previous=prior.get(name), count=0)
            calls[name]["count"] += 1

    # This CLI runs one protocol per process. No input samples or argv are recorded.
    sys.addaudithook(record)
    sys.argv = [str(here/script)]+[x if x in ("--variant", "energy") else str(root/x) for x in args]
    output = io.StringIO()
    with redirect_stdout(output):
        runpy.run_path(sys.argv[0], run_name="__main__")
    result = json.loads(output.getvalue())
    if not calls or result != fixed[group]:
        raise ValueError("missing probes or result drift")
    for name, info in calls.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError("probe changed")
    return dict(group=group, matched=True, calls=calls)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("group", choices=("gap", "joint", "motion"))
    args = parser.parse_args()
    print(json.dumps(run(args.root, args.group), allow_nan=False))

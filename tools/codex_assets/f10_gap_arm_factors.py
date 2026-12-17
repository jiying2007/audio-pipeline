"""Static Cortex-A7 factorial comparison; no validation corpus or device."""
import argparse
from itertools import product
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from f10_window_grid import IDS, RATE, cases, digest, read

ROOT = Path(__file__).resolve().parents[2]
ARM = "/opt/gcc-linaro-6.3.1-2017.02-x86_64_arm-linux-gnueabihf/bin/arm-linux-gnueabihf-gcc -g -ffp-contract=off -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -fstack-usage -O3 -std=c11 -Wall -Wextra -Werror -DAP_BUILD_AEC_NLMS=1 -I/tmp/f104.ZfcoI3NC/instance -I/tmp/ap101.8xubX2VR/ap6-nlms15e/pipeline/generated -Iinclude -Isrc -Itests/research/f10_reference".split()
HOST = "cc -O3 -std=c11 -Wall -Wextra -Werror -DAP_BUILD_AEC_NLMS=1 -I/tmp/f104.ZfcoI3NC/instance -I/tmp/ap101.8xubX2VR/ap6-nlms15e/pipeline/generated -Iinclude -Isrc -Itests/research/f10_reference".split()
PREFIX = ARM[0][:-3]


def execute(args, data=None):
    return subprocess.run(args, input=data, capture_output=True, cwd=ROOT, timeout=30, check=True)


def section(code, start, stop):
    begin = code.index(start)
    return code[begin:code.index(stop, begin)]


def variant(a, b, write, tolerance, trace):
    code = b if tolerance else a
    for enabled, start, stop in (
            (write, "            c->residue = value - corrected;", "            echo_out[i] +="),
            (trace, "            prepare_reference(&state", "            correct_output(&correction")):
        code = code.replace(section(code, start, stop), section(b if enabled else a, start, stop))
    return code.encode()


def measure(code, folder):
    obj = folder / "probe.o"
    execute(ARM + ["-x", "c", "-c", "-", "-o", obj], code)
    sizes = execute([PREFIX+"size", obj]).stdout.splitlines()[1].split()[:3]
    symbols = execute([PREFIX+"nm", "-u", obj]).stdout.decode().splitlines()
    stack = obj.with_suffix(".su").read_text()
    main, = re.findall(r":main\s+(\d+)\s+static", stack)
    info = execute([PREFIX+"readelf", "--debug-dump=info", obj]).stdout.decode()
    ref, = re.findall(r": correction_t\n(?:[^\n]*\n){0,4}?[^\n]*DW_AT_type\s+: <0x(\w+)>", info)
    struct = info[info.index("<1><"+ref+">"):]
    state = int(re.search(r"DW_AT_byte_size\s+: (\d+)", struct).group(1))
    return dict(text=int(sizes[0]), data=int(sizes[1]), bss=int(sizes[2]), stack=int(main),
                state=state, symbols=[s.split()[-1] for s in symbols], source=digest(code),
                object=digest(obj.read_bytes()), stack_sha=digest(stack.encode()))


def samples():
    stress = read(347, "0ccc9b61b60c5c32bfda48f659faeadcd24bb4d8aac8e47fed097bb85c18804e")["levels"]
    for case, _, mic, ref in cases(IDS):
        i = case["case"]
        if i not in (3, 8, 11):
            continue
        n = 3 if i == 8 else 2
        start = int((case["window_sec"][0]-.5)*RATE)
        w = slice(start, start+64000)
        data = np.column_stack((mic[w, 0].reshape(-1, 160), ref[w].reshape(-1, 160))).astype("=i2")
        for level in (99, 100, 101):
            row = data.copy()
            row[200+n, 160:] = np.rint(row[200+n, 160:]*(level/100))
            raw = row.tobytes()
            if level != 100:
                anchor, = [r for r in stress[str(level)]["rows"] if r["key"] == [i, 0, n]]
                if digest(raw) != anchor["clean"]:
                    raise ValueError("source drift")
            yield n, raw


def evaluate(base, full, pin, dry_run):
    read(407, pin)
    a, b = base.read_text(), full.read_text()
    if [digest(p.read_bytes()) for p in (base, full)] != [
            "7b40e2195bcce35e0c9bf48fe4c79b0b109493e011acd6da1b2227b1f51d5757",
            "35e5273bc7aefb4190697401f8e32382ff0821b5c5fb7a9ab9e5353769467726"]:
        raise ValueError("source identity")
    if variant(a, b, 0, 0, 0) != base.read_bytes() or variant(a, b, 1, 1, 1) != full.read_bytes():
        raise ValueError("endpoints")
    if dry_run:
        return dict(variants=8)
    jobs = list(samples())
    if len(jobs) != 9:
        raise ValueError("coverage")
    rows, waveforms = {}, {}
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        exe = folder / "host"
        for key in product((0, 1), repeat=3):
            label = "".join(map(str, key))
            code = variant(a, b, *key)
            result = measure(code, folder)
            if result != measure(code, folder):
                raise ValueError("build drift")
            rows[label] = result
            execute(HOST + ["-x", "c", "-", "src/arch/scalar/ap_kernels_scalar.c", "-lm", "-o", exe], code)
            outputs = []
            for n, raw in jobs:
                p = execute([exe, str(n)], raw)
                if len(p.stdout) != 5*400*160*4 or bool(p.stderr) != bool(key[2]):
                    raise ValueError("host protocol")
                outputs.append(digest(p.stdout))
            if key[2] and outputs != waveforms[label[:2]]:
                raise ValueError("trace changes output")
            waveforms[label[:2]] = outputs
    for label, expected in (("000", [4860, 34448, 9256]), ("111", [5440, 34480, 9264])):
        if [rows[label][k] for k in ("text", "stack", "state")] != expected:
            raise ValueError("endpoint resources")
    return dict(rows=rows, waveforms=waveforms, arm=ARM, host=HOST,
                compiler=execute([ARM[0], "--version"]).stdout.decode().splitlines()[0],
                compiler_sha=digest(Path(ARM[0]).read_bytes()))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("full", type=Path)
    cli.add_argument("pin")
    cli.add_argument("--dry-run", action="store_true")
    print(json.dumps(evaluate(**vars(cli.parse_args())), allow_nan=False))

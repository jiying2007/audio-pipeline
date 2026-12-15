"""FE-F10-484 deterministic development replay. No speech or device claims."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np

FS = 16000
N = 8 * FS
WIN = slice(3 * FS, 7 * FS)
NEAR = ("clean", "double", "weak", "mixed")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pcm(x):
    if not np.isfinite(x).all() or np.max(np.abs(x)) >= 32767:
        raise ValueError("invalid fixture")
    return np.rint(x).astype("<i2")


def cases(seed):
    rng = np.random.default_rng(seed)
    t = np.arange(N) / FS

    def voice(f):
        phase = 2 * np.pi * np.cumsum(f + 24*np.sin(17*t) + 13*np.sin(7*t)) / FS
        env = np.maximum(0, np.sin(f/10*t)+0.45)
        return env * (sum(np.sin(k*phase)/k for k in range(1, 16))
                      + 0.14*rng.normal(size=N))

    def delay(x, n):
        return np.pad(x[:-n], (n, 0))

    near = pcm(1700*voice(158)).astype(float)
    ref = pcm(2700*voice(221)).astype(float)
    noise = rng.normal(0, 570, (N, 2))
    phase = 2*np.pi*(90*t + 10*t*t)
    motor = np.column_stack([sum(500*np.sin(k*phase+j*0.5) for k in (1, 3, 6))
                             for j in (0, 1)]) + 0.35*noise
    echo = np.column_stack([0.55*delay(ref, 312+j)+0.22*delay(ref, 574+j)
                            for j in (0, 2)])
    changed = echo.copy()
    changed[4*FS:] = 0.8*echo[4*FS-124:-124]
    gap = ref.copy()
    gap[4*FS:4*FS+7200] = 0
    zero = np.zeros(N)
    for name, bg, render, speech in (
            ("clean", 0, zero, near), ("noise", noise, zero, zero),
            ("motor", motor, zero, zero), ("echo", echo, ref, zero),
            ("gap", echo, gap, zero), ("change", changed, ref, zero),
            ("double", echo, ref, near), ("weak", echo, ref, near*0.2),
            ("mixed", noise, zero, near)):
        mic = pcm(np.broadcast_to(speech[:, None]+bg, (N, 2)))
        yield name, mic, pcm(render), speech


def db(x):
    return 10*np.log10(max(x, 1e-20))


def power(x):
    return np.mean(x.astype(float)**2)


def align(y, s):
    cross = np.fft.irfft(np.fft.rfft(y, 2*N)*np.fft.rfft(s, 2*N).conj())
    return int(np.argmax(abs(cross[:FS//5])))


def measure(name, mic, y, s, lag, gain):
    x = y[WIN.start+lag:WIN.stop+lag].astype(float)
    row = dict(clips=int(np.sum((y == -32768) | (y == 32767))),
               sha256=digest(y.tobytes()), silent=not bool(np.any(x)))
    if name in NEAR:
        target = s[WIN]
        g = np.mean(x*target)/power(target)
        if name == "clean":
            if abs(g) < 1e-4:
                raise ValueError("invalid calibration gain")
            gain = g
        row.update(projection=g, relative_db=db((g/gain)**2),
                   sisdr=db(power(g*target))-db(power(x-g*target)))
    else:
        raw = db(power(mic[WIN, 0]))-db(power(x))
        row.update(raw_db=raw, corrected_db=raw+db(gain**2))
    return row, gain


def gate(rows, base):
    failures = []
    for seed, group in rows.items():
        changes = {}
        for name, row in group.items():
            old = base[seed][name]
            if row["silent"] or old["silent"] or row["clips"] > old["clips"]:
                failures.append([seed, name, "invalid-or-clipping"])
            if name in NEAR:
                for key, margin in (("sisdr", 0.3), ("relative_db", 1)):
                    if row[key] < old[key]-margin:
                        failures.append([seed, name, key])
            else:
                changes[name] = row["corrected_db"]-old["corrected_db"]
                if changes[name] < 0:
                    failures.append([seed, name, "residual"])
        if max(changes[k] for k in ("noise", "motor", "echo")) < 1:
            failures.append([seed, "gain<1dB"])
    return failures


def replay(command, vendor, folder):
    mic_path, ref_path, out = [folder/k for k in ("mic", "ref", "out")]
    rows = {}
    for seed in (484, 485):
        rows[seed] = {}
        gain = None
        for name, mic, ref, s in cases(seed):
            if vendor:
                np.column_stack((mic, ref)).reshape(-1, 256, 3).transpose(0, 2, 1).tofile(mic_path)
                args = [mic_path, out]
            else:
                mic.tofile(mic_path)
                ref.tofile(ref_path)
                args = [mic_path, ref_path, out]
            out.unlink(missing_ok=True)
            run = subprocess.run(command+args, timeout=90, check=True, capture_output=True)
            if out.stat().st_size != N*2:
                raise ValueError("output size")
            y = np.fromfile(out, "<i2")
            if name == "clean":
                lag = align(y, s)
            row, gain = measure(name, mic, y, s, lag, gain)
            row.update(lag=lag, input=digest(mic.tobytes()+ref.tobytes()))
            if vendor:
                row["arena"] = int(run.stderr.split(b"arena=")[-1])
            rows[seed][name] = row
    return rows


def compare(build, baseline, modes):
    original = json.loads(baseline.read_text())["rows"]
    data, failures = {}, {}
    with tempfile.TemporaryDirectory(dir=build) as temp:
        for backend in ("MDF", "NLMS"):
            for mode in modes:
                label = backend+mode
                rows = replay([build/backend/"probe", mode], False, Path(temp))
                rows = {str(k): v for k, v in rows.items()}
                if mode == "0" and rows != original[backend]:
                    raise ValueError("default mismatch")
                data[label] = rows
                for key in ("A", backend, backend+str(int(mode)-1)):
                    if key not in original and key not in data:
                        continue
                    base = original.get(key, data.get(key))
                    for seed in rows:
                        for case in rows[seed]:
                            if rows[seed][case]["input"] != base[seed][case]["input"]:
                                raise ValueError("input mismatch")
                    failures[label+"/"+key] = gate(rows, base)
                print(label, "measured", flush=True)
    return dict(rows=data, failures=failures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("result", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--qemu", type=Path)
    group.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    if args.baseline:
        result = compare(args.build, args.baseline, "012")
        args.result.write_text(json.dumps(result, allow_nan=False, sort_keys=True, indent=2)+"\n")
        return
    commands = {}
    if args.qemu:
        for mode in "ABC":
            commands[mode] = [args.qemu, args.build/"vendor", mode]
    for backend in ("MDF", "NLMS"):
        base = [args.build/backend/"ap_process_pcm", "--profile", "call", "--mic-channels", "2"]
        commands[backend] = base
        commands[backend+"08"] = base+["--ns-floor", "0.08"]
    data = {}
    with tempfile.TemporaryDirectory(dir=args.build) as temp:
        for label, command in commands.items():
            data[label] = replay(command, len(label)==1, Path(temp))
            print(label, "measured", flush=True)
    gates = {}
    for key in ("MDF", "NLMS"):
        gates[key+"08/"+key] = gate(data[key+"08"], data[key])
    if args.qemu:
        for key in data:
            if key != "A":
                gates[key+"/A"] = gate(data[key], data["A"])
    args.result.write_text(json.dumps(dict(rows=data, failures=gates), allow_nan=False,
                                      sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main()

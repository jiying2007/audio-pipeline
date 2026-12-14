"""FE-F10-RPM-01. Local, disclosed development data only. No audio exports."""
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "build/f10-audio-test"
RATE = 16000
WINDOW = np.sqrt(np.hanning(321)[:-1])


def verify(data, digest):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("F10 source or output identity mismatch")


def checked(path, digest):
    data = path.read_bytes()
    verify(data, digest)
    return data


def pcm(path, channels):
    with wave.open(str(path), "rb") as f:
        if (f.getframerate() != RATE or f.getsampwidth() != 2
                or (channels and channels != f.getnchannels())):
            raise ValueError("unexpected WAV format")
        x = np.frombuffer(f.readframes(f.getnframes()), "<i2")
        return x.reshape(-1, f.getnchannels())


def manifests():
    records = json.loads(checked(BASE / "f10-recording-verification/verification.json",
        "716325b1d522df57943402c81860c5beb78ff869e4ce19f34c20be79f4c5bba8"))
    stages = json.loads(checked(BASE / "f10-full-chain/stage-ablation.json",
        "46f2933362fd8c0984973d64c245dab650869a4a650afbdcb5b5e1fe9e850d63"))
    return records, stages


def source(case, old):
    folder = ROOT / "tests/audio" / case["id"]
    for name, digest in case["original_sha256"].items():
        checked(folder / name, digest)
    # The captured output ends before the final partial microphone frame.
    count = len(pcm(folder / "output.wav", 1)) // 160 * 160
    mic = pcm(folder / "mic.wav", 2)[:count]
    render = pcm(folder / "ref_raw.wav", 2)[:count, 0]
    verify(mic.tobytes(), old["input_sha256"]["mic"])
    verify(render.tobytes(), old["input_sha256"]["render"])
    return folder, mic, render


def replay(tmp):
    records, stages = manifests()
    probe = BASE / "f10-motor-low-end/refined/candidate-probe"
    checked(probe, stages["probe_sha256"])
    signals = {}
    for index in range(16):
        case, old = records["cases"][index], stages["cases"][index]
        if case["case"] != index + 1 or old["case"] != case["case"]:
            raise ValueError("case order mismatch")
        _, mic, render = source(case, old)
        (tmp / "mic").write_bytes(mic.tobytes())
        (tmp / "render").write_bytes(render.tobytes())
        levels = {}
        for arm in ("F", "before_agc", "without_res_before_agc", "aec_output"):
            metric = old["metrics"][arm]
            out = tmp / f"{index}-{arm}.pcm"
            subprocess.run(["rtk", str(probe), "--profile", "call", "--sample-rate", "16000",
                            "--mic-channels", "2", "--probe-sync-initial", "0", "--probe-sync-fixed",
                            "--probe-tail-ms", "48", "--probe-disable-mask", str(metric["disable_mask"]),
                            "--metrics-jsonl", str(tmp / "metrics"), str(tmp / "mic"),
                            str(tmp / "render"), str(out)], timeout=45, check=True,
                           stdout=subprocess.DEVNULL)
            raw = checked(out, metric["output_sha256"])
            x = np.frombuffer(raw, "<i2").astype(float)[metric["latency_samples"]:]
            a, b = case["window_sec"]
            levels[arm] = np.mean(x[a * RATE:b * RATE] ** 2)
            if arm == "before_agc":
                signals[index + 1] = x
        print(json.dumps(dict(case=index + 1, matches=4,
                              agc_delta_db=10 * np.log10(levels["F"] / levels["before_agc"])),
                         allow_nan=False))
    return signals


def spectrum(x):
    z = np.pad(x, 160)
    return np.fft.rfft([z[i:i + 320] * WINDOW for i in range(0, len(x) + 1, 160)])


def suppress(x, noise):
    spec = spectrum(x)
    power = abs(spec) ** 2
    gain = np.maximum(0.5, power / np.maximum(power + noise, 1e-15))
    frames = np.fft.irfft(spec * gain) * WINDOW
    y = np.zeros(len(x) + 320)
    for j, frame in enumerate(frames):
        y[j * 160:j * 160 + 320] += frame
    return y[160:-160]


def score(y, near):
    projected = near * ((near @ y) / (near @ near))
    return 10 * np.log10(np.sum(projected ** 2) / np.sum((y - projected) ** 2))


def main():
    with TemporaryDirectory() as folder:
        x = replay(Path(folder))
    templates = {k: np.median(abs(spectrum(x[k][4 * RATE:5 * RATE])) ** 2, axis=0)
                 for k in (5, 13)}
    for k, other in ((5, 13), (13, 5)):
        noise = x[k][5 * RATE:6 * RATE]
        near = x[k - 3][8 * RATE:9 * RATE]
        if not np.allclose(suppress(noise, 0), noise, atol=1e-8):
            raise ValueError("overlap-add mismatch")
        drops = [10 * np.log10((noise @ noise) / np.sum(suppress(noise, templates[j]) ** 2))
                 for j in (k, other)]
        deltas = []
        for scale in (1, 0.5):
            mixed = noise + scale * near
            deltas.append(score(suppress(mixed, templates[k]), near) - score(mixed, near))
        print(json.dumps(dict(batch_rpm=240 if k == 5 else 480, matched_db=drops[0],
                              mismatched_db=drops[1], delta_si_sdr_db=deltas,
                              meets_local_targets=bool(drops[0] >= 3 and drops[0] > drops[1]
                                                       and min(deltas) >= -0.3)), allow_nan=False))


if __name__ == "__main__":
    main()

"""MOTION-06. Evaluate a fixed, telemetry-gated high-band noise estimate."""
import json

import numpy as np

from rpm import RATE, WINDOW, score, spectrum
from transfer import cases, read_rows, speeds, wheel_reports


def activity(folder, seconds):
    ticks = [row for row in read_rows(folder, "frames.csv") if row["stage"] == "0"]
    starts = np.array([int(row["file_sample_offset"]) for row in ticks])
    sizes = np.array([int(row["samples"]) for row in ticks])
    times = np.array([int(row["mono_us"]) for row in ticks])
    if (not len(times) or starts[0] != 0 or np.any(sizes <= 0)
            or np.any(np.diff(times) < 0) or np.any(np.diff(starts) != sizes[:-1])
            or starts[-1]+sizes[-1] < (seconds+1)*RATE):
        raise ValueError("incomplete motion audio clock")
    origin = np.min(times - starts * 1e6 / RATE)
    command = abs(int(json.loads((folder / "session.json").read_text())["forward_rpm"]))
    if command not in (240, 480):
        raise ValueError("unsupported command")
    reports = wheel_reports(read_rows(folder, "events.csv"))
    # Use the timestamp of the first real sample in each padded STFT window.
    at = origin + seconds*1e6 + np.maximum(0, np.arange(101)-1)*10000
    return np.min(speeds(reports, at), axis=1) >= command/2


def apply_gain(x, noise, active, subtract=False):
    spec = spectrum(x)
    power = abs(spec)**2
    freq = np.fft.rfftfreq(320, 1/RATE)
    mask = active[:, None] & (freq >= 1000) & (freq < 7500)
    if subtract:
        raw = np.sqrt(np.maximum(0, 1 - noise / np.maximum(power, 1e-15)))
    else:
        raw = power / np.maximum(power+noise, 1e-15)
    gain = np.where(mask, np.maximum(0.5, raw), 1)
    frames = np.fft.irfft(spec*gain)*WINDOW
    y = np.zeros(len(x)+320)
    for j, frame in enumerate(frames):
        y[160*j:160*j+320] += frame
    return y[160:-160]


def powers(x):
    p = abs(np.fft.rfft(x * np.hanning(RATE)))**2
    return np.array([p[1000:3400].sum(), p[3400:7500].sum()])


def training_signal(mics, spatial):
    if not spatial:
        return mics[:, 0]
    return (mics[:, 0] - mics[:, 1]) / np.sqrt(2)


def experiment(subtract=False, spatial=False):
    # Keep each microphone contiguous, as in the original single-channel score.
    records = {c["case"]: (folder, mic.astype(float, order="F"))
               for c, folder, mic, _ in cases((1, 2, 5, 9, 10, 13))}
    for k in (5, 13):
        folder, mics = records[k]
        dev = slice(4*RATE, 5*RATE)
        train = activity(folder, 4)
        if not train.any():
            raise ValueError("missing motion observations")
        motion = np.median(abs(spectrum(training_signal(mics[dev], spatial))[train])**2, axis=0)
        quiet = np.median(abs(spectrum(training_signal(records[k-4][1][dev], spatial)))**2, axis=0)
        noise = np.maximum(motion-quiet, 0)
        test = mics[5*RATE:6*RATE, 0]
        active = activity(folder, 5)
        control = apply_gain(test, noise, np.zeros_like(active), subtract)
        if not np.allclose(control, test, atol=1e-8, rtol=0):
            raise ValueError("inactive bypass changed samples")
        drop = 10*np.log10(powers(test)/powers(apply_gain(test, noise, active, subtract)))
        near = records[k-3][1][8*RATE:9*RATE, 0]
        deltas = []
        for level in (1, 0.5):
            mixed = test+level*near
            deltas.append(score(apply_gain(mixed, noise, active, subtract), near)-score(mixed, near))
        yield dict(case=k, active_train=int(train.sum()), active_test=int(active.sum()),
                   attenuation_db=drop.tolist(), delta_si_sdr_db=deltas,
                   met=bool(min(drop) >= 3 and min(deltas) >= -0.3))


if __name__ == "__main__":
    print(json.dumps(list(experiment()), allow_nan=False, sort_keys=True))

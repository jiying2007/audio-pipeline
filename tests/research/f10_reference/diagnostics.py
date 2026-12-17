"""FE-F10 development diagnostics. Raw spectra remain in memory."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from isolate import signals, run
from transfer import cases, motion, RATE


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def spectra(build, profile, scene):
    mic, ref, _ = signals(scene)
    data = np.column_stack((mic.reshape(-1, 160), ref.reshape(-1, 160))).astype(np.int16)
    args = [profile, "3"]
    observed = subprocess.run([str(build / "f10_band"), *args], input=data.tobytes(),
                              capture_output=True, timeout=45, check=True)
    if observed.stdout != run(build / "f10_stages", args, mic, ref, np.int16).astype(np.int16).tobytes():
        raise ValueError("trace changed PCM")
    v = np.frombuffer(observed.stderr, np.float32).reshape(400, 257, 8).astype(float)
    if (not np.isfinite(v).all() or v.min() < 0 or v[:, :, 4:].max() > 1
            or not np.allclose(v[:, :, 4]*v[:, :, 5], v[:, :, 6], atol=1e-7, rtol=0)):
        raise ValueError("invalid band telemetry")
    return v


def bands(build):
    # Same analysis window as the 16 kHz front end. Use a shared frequency
    # coordinate for the counterfactual echo-only signal.
    voice = signals("double")[2]
    window = np.sin(np.pi*(np.arange(320)+0.5)/320)
    frames = np.pad(voice, (160, 0))
    weight = abs(np.fft.rfft([frames[i:i+320]*window for i in range(0, len(voice), 160)],
                             n=512))**2
    keys = ("power", "noise", "speech", "echo_gated", "ns", "res", "joint", "active")
    for profile in ("call", "assistant"):
        pure = spectra(build, profile, "echo")
        for scene in ("echo", "double", "weak"):
            trace = pure if scene == "echo" else spectra(build, profile, scene)
            if not np.array_equal(pure[:200], trace[:200]):
                raise ValueError("unmatched pre-onset states")
            for name, sl in (("onset", slice(200, 210)), ("late", slice(300, 400))):
                w = weight[sl]
                w = w / w.sum()
                averages = np.sum(w[:, :, None]*trace[sl], axis=(0, 1))
                baseline = np.sum(w*pure[sl, :, 1])
                yield dict(profile=profile, scene=scene, period=name,
                           noise_delta_db=10*np.log10(averages[1]/baseline),
                           **dict(zip(keys, averages)))


def spatial(x):
    frames = x.reshape(-1, 1600, 2).astype(float)
    z = np.fft.rfft(frames, axis=1)
    freq = np.fft.rfftfreq(1600, 1/RATE)
    z[:, (freq < 300) | (freq > 3400)] = 0
    a, b = np.fft.irfft(z, axis=1).transpose(2, 0, 1)
    total = np.sum(a*a+b*b, axis=1)
    if np.any(total == 0):
        raise ValueError("empty spatial observation")
    diff = np.sum((a-b)**2, axis=1) / total
    lags = np.arange(-2, 3)
    corr = []
    for lag in lags:
        u = a[:, max(lag, 0):1600+min(lag, 0)]
        v = b[:, max(-lag, 0):1600-max(lag, 0)]
        corr.append(abs(np.sum(u*v, axis=1))/np.sqrt(np.sum(u*u, axis=1)*np.sum(v*v, axis=1)))
    if not np.isfinite(corr).all():
        raise ValueError("undefined correlation")
    peaks = lags[np.argmax(corr, axis=0)]
    return dict(blocks=len(a), difference=float(np.median(diff)),
                median_abs_lag=float(np.median(abs(peaks))), agreement=np.median(np.max(corr, axis=0)))


def delay(mic, render, edge, maximum=1920):
    # At positive lag the microphone trails render. No post-gap audio is used.
    if edge < RATE + maximum or edge > min(len(mic), len(render)):
        raise ValueError("insufficient lag history")
    m = mic[edge-RATE:edge].astype(float)
    r = render[edge-RATE-maximum:edge].astype(float)
    m -= m.mean()
    sums = np.r_[0, np.cumsum(r)]
    squares = np.r_[0, np.cumsum(r*r)]
    energy = squares[RATE:]-squares[:-RATE]-(sums[RATE:]-sums[:-RATE])**2/RATE
    if m @ m <= 0 or np.min(energy) <= 0:
        return None
    cross = np.fft.irfft(np.fft.rfft(r, 32768)*np.fft.rfft(m[::-1], 32768), 32768)
    score = (abs(cross[RATE-1:RATE+maximum])/np.sqrt(energy*(m @ m)))[::-1]
    lag = int(np.argmax(score))
    return lag, score[lag]


def lag_case(program, case, mic, render):
    start = int((case["window_sec"][0]-0.5)*RATE)
    estimate = delay(mic, render, start+32000)
    if estimate is None:
        return dict(case=case["case"], delta_db=None, reason="zero variance")
    lag, corr = estimate
    x = mic[start:start+64000]
    r = render[start-lag:start-lag+64000]
    outputs = [run(program, [arm, "10"], x, r, np.float32)
               for arm in ("intact", "zero", "pause")]
    if any(not np.array_equal(y[:32000], outputs[0][:32000]) for y in outputs[1:]):
        raise ValueError("noncausal gap prefix")
    mse = [np.mean((y[33600:41600]-outputs[0][33600:41600])**2) for y in outputs[1:]]
    return dict(case=case["case"], lag_samples=lag, abs_corr=corr, mse=mse,
                delta_db=10*np.log10(mse[1]/mse[0]) if min(mse) > 0 else None)


def sound(x, rpm):
    p = abs(np.fft.rfft(x*np.hanning(RATE)))**2
    f = np.arange(80, 1000)
    phase = f/(rpm/60)
    off = abs(phase-np.rint(phase)) > 0.25
    powers = np.array([p[a:b].sum() for a, b in ((80, 1000), (1000, 3400), (3400, 7500))])
    if min(powers) <= 0:
        raise ValueError("empty power band")
    return powers, p[f[off]].sum()/powers[0], int(f[np.argmax(p[f])])


def recorded(program):
    wheels = {r["case"]: r["windows"] for r in motion()}
    space, gaps, noise, quiet = [], [], [], {}
    for case, _, mic, ref in cases(range(1, 17)):
        i = case["case"]
        a, b = case["window_sec"]
        space.append(dict(case=i, **spatial(mic[a*RATE:b*RATE])))
        if i in (3, 4, 7, 8, 11, 12, 15, 16):
            gaps.append(lag_case(program, case, mic[:, 0], ref))
        if i in (1, 9):
            quiet[i] = mic[:, 0]
        if i in (5, 13):
            for j, info in enumerate(wheels[i]):
                if not info:
                    raise ValueError("invalid motion window")
                rpm = info["mean_rpm"]
                sl = slice((4+j)*RATE, (5+j)*RATE)
                p, fraction, peak = sound(mic[sl, 0], rpm)
                base, _, _ = sound(quiet[i-4][sl], rpm)
                noise.append(dict(case=i, start=4+j, rpm=rpm, peak_hz=peak,
                                  off_fraction=fraction, delta_db=(10*np.log10(p/base)).tolist()))
    d = [b["difference"]-a["difference"] for a, b in zip(space[::2], space[1::2])]
    v = [r["delta_db"] for r in gaps]
    return dict(space=space, pair_deltas=d, same_direction=bool(min(d)>0 or max(d)<0),
                gaps=gaps, gap_met=bool(None not in v and max(v)<=0.3 and min(v)<=-1),
                noise=noise, off_order_met=bool(len(noise)==4 and min(
                    r["off_fraction"] for r in noise)>0.5))


def minimum_gain(build):
    for profile in ("call", "assistant"):
        for scene in ("double", "weak", "echo"):
            mic, ref, near = signals(scene)
            x = near[32000:-160]
            a, b = (run(build / name, [profile, "3"], mic, ref, np.int16)[32160:]
                    for name in ("f10_stages", "f10_min"))
            if scene == "echo":
                delta = 10*np.log10(np.sum(b*b)/np.sum(a*a))
                met = delta <= 0.3
            elif scene == "weak":
                delta = np.sum((b-a)*x)/np.sum(x*x)
                met = delta >= 0.03
            else:
                delta = np.sum((b-x)**2-(a-x)**2)/np.sum(x*x)
                met = delta <= 0
            yield dict(profile=profile, scene=scene, delta=delta, met=bool(met))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("build", type=Path)
    parser.add_argument("--recorded", action="store_true")
    args = parser.parse_args()
    build = args.build.resolve()
    result = dict(bands=list(bands(build)), minimum_gain=list(minimum_gain(build)),
                  hashes={p: digest(build / p)
                          for p in ("f10_stages", "f10_band", "f10_gap", "f10_min")})
    if args.recorded:
        result.update(recorded(build / "f10_gap"))
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

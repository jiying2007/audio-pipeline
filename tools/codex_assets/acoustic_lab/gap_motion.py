"""Development-only paired residuals and nonstationary two-mic noise probes."""
import argparse
import json
from pathlib import Path

import numpy as np

from .echo_verify import execute, packet


def db(a, b):
    return float(10*np.log10((np.sum(a*a)+1.)/(np.sum(b*b)+1.)))


def check(build, emulator=None, transfer=False):
    prefix = [emulator] if emulator else []

    def echo(mic, ref):
        cmd = [*prefix, build / "echo_run", "partitioned"]
        data = packet(mic, ref)
        result = execute(cmd, data)[0].stdout
        short = execute(cmd, data[:64*256*6])[0].stdout
        if len(short) != 64*256*16 or not result.startswith(short):
            raise ValueError("echo prefix")
        out = np.frombuffer(result, "<f8").reshape(mic.shape)
        if not np.isfinite(out).all():
            raise ValueError("nonfinite output")
        return out

    def spectrum(pair):
        data = pair.astype("<f8").tobytes()
        cmd = [*prefix, build / "spectrum_run"]
        result = execute(cmd, data)[0].stdout
        short = execute(cmd, data[:64*256*16])[0].stdout
        y = np.frombuffer(result, "<i2")
        if len(y) != len(pair) or np.any(y[:256]) or len(short) != 64*256*2 or not result.startswith(short):
            raise ValueError("spectrum delay or prefix")
        if np.max(np.abs(y.astype(float))) >= 32767:
            raise ValueError("clipped")
        return y[256:].astype(float)

    rows = {}
    for seed, delays in [(10501, (63, 78)), (10502, (117, 108))]:
        rng = np.random.default_rng(seed)
        n = 256*240
        ref = rng.integers(-4500, 4501, n, dtype=np.int16)
        pair = np.column_stack([np.pad(ref.astype(float), (lag, 0))[:n]*gain
                                for lag, gain in zip(delays, (0.7, 0.45))])
        pair = np.rint(pair)
        gap = slice(52*256, 72*256)
        lost = ref.copy()
        lost[gap] = 0
        residual = echo(pair, lost)
        near = np.zeros(n)
        near[gap] = rng.integers(-45, 46, gap.stop-gap.start)
        talk = echo(pair+near[:, None], lost)
        if transfer:
            # Use an unrelated low-level source at exactly the learned
            # direction after playback stops. It must remain audible.
            quiet = pair.copy()
            quiet[gap] = np.rint(quiet[gap]/16)
            quiet_out = echo(quiet, lost)
            inside = slice(gap.start+256, gap.stop)
            source = quiet[inside]
            v = near[inside, None]
            mixed = talk[inside]
            # Separate motion probe, independent of tracking_stress.
            period = 56 if seed == 10501 else 104
            g = np.random.default_rng(seed+100)
            excitation = g.integers(-3500, 3501, n, dtype=np.int16)
            def room():
                h = g.normal(size=(800, 2))*np.exp(-np.arange(800)[:, None]/400)
                h *= 0.55/np.linalg.norm(h, axis=0)
                return np.column_stack([np.convolve(excitation, ch)[:n] for ch in h.T])
            weight = 0.5+0.5*np.sin(2*np.pi*np.arange(n)[:, None]/(period*256))
            moving = np.rint(weight*room()+(1-weight)*room())
            tracked = echo(moving, excitation)
            rows[seed] = dict(
                quiet_projection=float(np.sum(source*quiet_out[inside])/np.sum(source*source)),
                talk_projection=float(np.sum(v*mixed)/(2*np.sum(v*v))),
                talk_rms=float(np.sqrt(np.mean((mixed-v)**2))),
                moving_db=db(moving[100*256:], tracked[100*256:]))
            continue
        if not np.array_equal(echo(np.column_stack((near, near)), np.zeros_like(ref))[:, 0], near):
            raise ValueError("near passthrough")
        # Time-varying independent noise plus a moving delayed tonal component.
        t = np.arange(n)/16000.
        phase = 2*np.pi*(85*t+13*t*t)
        noise = rng.standard_normal((n, 2))*(420+230*np.sin(6*t[:, None]))
        noise += 260*np.sin(phase[:, None]+np.column_stack((0*t, 2*np.sin(4*t))))
        pitch = 2*np.pi*(180*t+4*np.sin(3*t))
        target = sum(900*np.sin(k*pitch)/k for k in range(1, 9))
        target *= 0.7+0.3*np.cos(7*t)
        window = slice(64*256, n-256)
        clean = target[window]
        mixed = spectrum(noise+target[:, None])[window]
        gain = float(clean @ mixed / (clean @ clean))
        rows[seed] = dict(gap_db=db(pair[gap], residual[gap]),
                          return_db=db(pair[gap.stop:], residual[gap.stop:]),
                          talk_error_rms=float(np.sqrt(np.mean((talk[gap]-near[gap,None])**2))),
                          noise_db=db(noise[window].mean(axis=1), spectrum(noise)[window]),
                          gain=gain, sisdr=db(gain*clean, mixed-gain*clean))
    return rows


def directions(build, emulator=None):
    """Replay the five frozen counterexamples, then separate generalization probes."""
    cmd = ([emulator] if emulator else []) + [build / "echo_run", "partitioned"]
    cases = [(100, 92, .42, .69, 0, 0), (74, 89, .42, .69, 0, 0),
             (51, 55, .72, .70, 0, 0), (74, 74, .70, .45, 0, 0),
             (53, 69, .70, .45, 1, 0),
             (61, 75, .68, .43, -2, 0), (87, 73, .48, .76, 3, 0),
             (71, 84, .66, .43, 1, 512), (67, 79, .69, .44, .5, 0),
             (74, 74, .65, .65, 0, 0)]
    rows = []
    for i, (left, right, x, y, shift, onset) in enumerate(cases):
        rng = np.random.default_rng(16011+i)
        n = 256*110
        ref = rng.integers(-4000, 4001, n, dtype=np.int16)
        mic = np.rint(np.column_stack([np.roll(ref, left)*x, np.roll(ref, right)*y]))
        mic[:left, 0] = 0
        mic[:right, 1] = 0
        gap = slice(60*256, 80*256)
        ref[gap] = 0
        near = rng.integers(-47, 48, 20*256)
        if i < 5:
            # Match the original boundary convention in the frozen replay.
            delayed = np.roll(near, int(shift))
        else:
            t = np.arange(len(near))
            delayed = np.rint(np.interp(t-shift, t, near, left=0., right=0.))
        target = np.column_stack([near, delayed])
        target[:onset] = 0
        mic[gap] += target
        data = packet(mic, ref)
        raw = execute(cmd, data)[0].stdout
        prefix = execute(cmd, data[:65*256*6])[0].stdout
        if len(prefix) != 65*256*16 or not raw.startswith(prefix):
            raise ValueError("changed gap prefix")
        out = np.frombuffer(raw, "<f8").reshape(mic.shape)[gap]
        if not np.isfinite(out).all():
            raise ValueError("nonfinite gap output")
        rows.append(dict(seed=16011+i, shift=shift, onset=onset,
                         rms=float(np.sqrt(np.mean((out-target)**2))),
                         projection=float(np.sum(out*target)/np.sum(target*target))))
    return {"development": rows[:5], "supplemental": rows[5:]}


def speech_gap(build, archive, emulator=None):
    """Post-selection diagnostic on verified training recordings only."""
    from ..f10_band_guard import development

    folder = Path(__file__).resolve().parents[3] / "docs/research/frontend-evolution-v1"
    cmd = ([emulator] if emulator else []) + [build / "echo_run", "partitioned"]
    rows = []
    gap = slice(60*256, 76*256)
    for index, (identity, clip) in enumerate(development(archive, folder)):
        rng = np.random.default_rng(17000+index)
        ref = rng.integers(-4000, 4001, 90*256, dtype=np.int16)
        mic = np.rint(np.column_stack((np.roll(ref, 68)*.7, np.roll(ref, 83)*.45)))
        mic[:68, 0] = 0
        mic[:83, 1] = 0
        t = np.arange(len(ref)) - gap.start + int(np.argmax(abs(clip))) - 24
        near = np.rint(80*np.interp(t, np.arange(len(clip)), clip, left=0., right=0.))
        target = np.column_stack((near, np.roll(near, 1)))[gap]
        mic[gap] += target
        ref[gap] = 0
        raw = execute(cmd, packet(mic, ref))[0].stdout
        out = np.frombuffer(raw, "<f8").reshape(mic.shape)[gap]
        if not np.isfinite(out).all() or not np.any(target):
            raise ValueError("invalid speech gap")
        rows.append(dict(clip=identity, rms=float(np.sqrt(np.mean((out-target)**2))),
                         projection=float(np.sum(out*target)/np.sum(target*target))))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--emulator", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    suite = parser.add_mutually_exclusive_group()
    suite.add_argument("--transfer", action="store_true",
                       help="probe weak directional sources and two dynamic rooms")
    suite.add_argument("--directions", action="store_true",
                       help="compare interchannel speech delays during missing render")
    suite.add_argument("--speech-gap", type=Path, help="verified development archive")
    args = parser.parse_args()
    if not args.dry_run:
        if args.speech_gap:
            result = speech_gap(args.build, args.speech_gap, args.emulator)
        elif args.directions:
            result = directions(args.build, args.emulator)
        else:
            result = check(args.build, args.emulator, args.transfer)
        print(json.dumps(result, allow_nan=False))

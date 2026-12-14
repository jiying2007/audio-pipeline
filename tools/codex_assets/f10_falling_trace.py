"""Independent reconstruction of FE-F10-286 from baseline traces and raw PCM."""
import numpy as np

from f10_jump_gates import THRESHOLD, dot, match


def fits(mic, ref):
    nonzero = ref != 0
    if not np.any(nonzero) or np.any(mic[~nonzero]):
        return False
    # Divide the endpoints directly so equal rational bounds round identically.
    signed = mic[nonzero]*np.sign(ref[nonzero])
    scale = np.abs(ref[nonzero].astype(float))
    return np.max((signed-.5)/scale) <= np.min((signed+.5)/scale)


def aligned(mic, ref, i):
    end = 160*i
    lag = 0
    if i >= 11:
        count = 161 if i == 11 else 320
        window = ref[end-1600-count+1:end]
        corr = np.correlate(window, mic[end-1600:end], "valid")[::-1]
        prefix = np.r_[0., np.cumsum(window*window)]
        power = (prefix[1600:]-prefix[:-1600])[::-1]
        gain = np.divide(corr, power, out=np.zeros_like(corr), where=power > 0)
        lag = int(np.argmax(gain*corr))
    return ref[end-lag-160:end-lag]


def reconstruct(a, mic, ref, bits, candidate):
    mic, ref = mic.astype(float), ref.astype(float)
    normal, peak, prior, original = a["audio"].astype(float).transpose(1, 0, 2)
    residual = np.zeros_like(prior)
    residual[1:] = a["shadow"][:-1]
    energy = dot(residual, residual)
    power = dot(prior, prior)
    cross = dot(residual, prior)
    cap = dot(normal, normal)*10**.03
    peak_power = dot(peak, peak)
    eligible = energy > 160
    added = (bits == 8) & eligible & np.r_[False, eligible[:-1]]
    out = original.astype(np.float32)
    for i in np.flatnonzero(added):
        if fits(mic[160*(i-1):160*i], aligned(mic, ref, i)):
            added[i] = False
            continue
        weight = 3/32
        if 4*energy[i] <= energy[i-1] and 4*cross[i]**2 >= energy[i]*power[i]:
            preserve = (peak_power[i] > cap[i] or
                        match(residual[i], ref, i)[1] > THRESHOLD)
            gain = np.sqrt((power[i] if preserve else cap[i])/energy[i])
            if gain*(1-2*np.finfo(np.float32).eps)*32768 <= 1:
                weight = 3/8
        out[i] = (1-weight)*original[i]+weight*candidate[i].astype(float)
    return added, out


def check_bounds():
    for x, r, ok in (([0, 0], [0, 0], False), ([0, -1], [1, -1], True),
                     ([0, -2], [1, -1], False), ([1, 2], [0, 2], False),
                     ([-32768, 32767], [-32768, 32767], True)):
        if fits(np.array(x, float), np.array(r, float)) != ok:
            raise ValueError("interval boundary")
    ref = np.random.RandomState(284).randint(-9000, 9001, 3200).astype(float)
    for hop, lag in ((10, 0), (11, 160), (12, 319)):
        mic = np.roll(ref, lag)
        if not np.array_equal(aligned(mic, ref, hop), mic[160*(hop-1):160*hop]):
            raise ValueError("history boundary")

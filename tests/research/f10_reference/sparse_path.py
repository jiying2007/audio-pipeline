"""FE-F10-53. One optional reflection with joint refit on strict history."""
import json
import sys

import numpy as np

from wide_path import protocol, run


PENALTY = -np.expm1(-(np.log(1600)+2*np.log(320))/1600)


def sparse(mic, ref, trace=None):
    m, r = (np.asarray(x, dtype=float) for x in (mic, ref))
    if any(x.shape != (64000,) or not np.isfinite(x).all() or
           np.max(abs(x)) > 32768 for x in (m, r)):
        raise ValueError("invalid PCM")
    y = m.copy()
    for i in range(1760, len(m), 160):
        history = r[max(0, i-1919):i]
        x = m[i-1600:i]
        cross = np.correlate(history, x, "valid")[::-1]
        sums = np.r_[0., np.cumsum(history**2)]
        power = (sums[1600:]-sums[:-1600])[::-1]
        gains = np.divide(cross, power, out=np.zeros_like(power), where=power > 0)
        k = np.argmax(cross*gains)
        a = gains[k]
        first = r[i-k-1600:i-k]
        error = x-a*first
        match = np.correlate(history, error, "valid")[::-1]
        scores = np.divide(match**2, power, out=np.zeros_like(power), where=power > 0)
        scores[k] = 0
        j = np.argmax(scores)
        b = 0.
        if scores[j] > 0:
            second = r[i-j-1600:i-j]
            dot = first@second
            det = power[k]*power[j]-dot*dot
            if det > np.finfo(float).eps*power[k]*power[j]:
                trial = match[j]*power[k]/det
                if trial*match[j] > PENALTY*(error@error):
                    b = trial
                    a -= b*dot/power[k]
        y[i:i+160] -= a*r[i-k:i+160-k]+b*r[i-j:i+160-j]
        if trace is not None:
            trace.append((int(k), int(j) if b else None))
    return y.reshape(400, 160)


def check():
    ref = np.random.RandomState(52).randint(-5000, 5000, 64000)
    for lag in (160, 240, 319, 320):
        mic = protocol.shift(ref, lag)
        out = sparse(mic, ref)
        if (not out[12:].any()) != (lag <= 319):
            raise ValueError("lag coverage")
        altered = ref.copy()
        altered[32000:] = 0
        if out[:200].tobytes() != sparse(mic, altered)[:200].tobytes():
            raise ValueError("future data")
        if lag == 160 and out[11].any():
            raise ValueError("first history")
    same = np.ones(64000)
    if sparse(same, same)[11:].any():
        raise ValueError("singular fit")
    pair = protocol.shift(ref, 13)-0.5*protocol.shift(ref, 273)
    if np.max(abs(sparse(pair, ref)[12:])) > 1e-8:
        raise ValueError("joint gain")


def audit():
    mic, ref, near = protocol.signals("weak")
    echo = mic-near
    rows = {}
    for case, m in (("direct", mic), ("two", mic+np.rint(protocol.shift(echo, 37)/2))):
        trace = []
        residual = sparse(m, ref, trace)
        if not np.isfinite(residual).all():
            raise ValueError("nonfinite")
        rows[case] = {}
        for label, segment in (("before", trace[:189]), ("after", trace[189:])):
            rows[case][label] = dict(frames=len(segment),
                                     selected=sum(j is not None for k, j in segment),
                                     correct_pair=sum((k, j) == (0, 37) for k, j in segment))
    return rows


if __name__ == "__main__":
    check()
    if sys.argv[1:] == ["--audit"]:
        print(json.dumps(audit()))
    else:
        run(sparse)

"""Frozen causal echo estimation and independent spectral reference."""
import numpy as np

HOP = 160
UPDATE = 8 * HOP
HISTORY = 4 * UPDATE
MAX_LAG = 1536


def estimate(x, ref):
    """Fit both channels to past data only. ref includes the lag prefix."""
    r = np.diff(ref.astype(float))
    y = np.diff(x.astype(float), axis=0)
    size = len(y)
    energy = np.cumsum(np.r_[0., r*r])
    norm = np.maximum(energy[size:] - energy[:-size], 0.)
    if norm[-1] < 1e6:
        return []
    spectrum = np.fft.rfft(r, 8192)
    result = []
    for channel in range(2):
        error = y[:, channel].copy()
        for _ in range(8):
            cross = np.fft.irfft(spectrum*np.fft.rfft(error, 8192).conj())[:MAX_LAG+1]
            score = abs(cross)/np.sqrt(np.maximum(norm, 1.)*(error@error+1.))
            j = int(np.argmax(score))
            if score[j] < 0.12 or norm[j] < 1e6:
                break
            coeff = np.clip(cross[j]/norm[j], -2., 2.)
            result.append((channel, MAX_LAG-j, coeff))
            error -= coeff*r[j:j+size]
    return result


def cancel(mic, ref):
    result = mic.astype(float)
    taps = []
    for pos in range(0, len(ref), UPDATE):
        if pos >= HISTORY+MAX_LAG:
            new = estimate(mic[pos-HISTORY:pos], ref[pos-HISTORY-MAX_LAG:pos])
            if new:
                taps = new
        end = min(pos+UPDATE, len(ref))
        for channel, delay, coeff in taps:
            result[pos:end, channel] -= coeff*ref[pos-delay:end-delay]
    return result


def spectral(pair):
    hop = 256
    window = np.sin(np.pi*(np.arange(2*hop)+0.5)/(2*hop))
    previous = np.zeros((hop, 2))
    tail = np.zeros(hop)
    out = np.zeros(len(pair))
    noise = np.zeros(hop+1)
    hold = 0
    for i in range(0, len(pair), hop):
        block = pair[i:i+hop]
        frame = np.vstack((previous, block))
        previous = block
        a, b = frame.T
        mid = np.fft.rfft(window*(a+b)*0.5)
        side = np.fft.rfft(window*(a-b)*0.5)
        noise = 0.9*noise+0.1*abs(side)**2
        ratio = (abs(side)**2).sum()/((abs(mid)**2).sum()+1.)
        hold = 20 if ratio < 0.05 else max(0, hold-1)
        coherence = max(a[2:-2] @ b[j:j+len(a)-4] for j in range(5))
        coherence /= np.sqrt((a@a)*(b@b)+1.)
        if coherence > 0.96 or ratio < 0.005:
            gain = 1.
        elif hold:
            gain = np.maximum(0.05, 1.-2*noise/(abs(mid)**2+1.))
        else:
            gain = 0.025
        samples = np.fft.irfft(mid*gain)*window
        out[i:i+hop] = samples[:hop]+tail
        tail = samples[hop:]
    return out


def fit(ref, residual, smooth=False, steps=8):
    """Two real filters packed in one complex vector, sharing a real operator."""
    n = len(ref)
    if residual.shape != (n, 2) or n <= MAX_LAG:
        raise ValueError("training dimensions")
    x = np.fft.fft(ref)
    power = abs(x)**2
    ridge = 0.001*power.mean()
    if ridge == 0:
        return np.zeros((MAX_LAG+1, 2))

    def transpose(signal):
        # Discard circular wrap in both the forward operator and its adjoint.
        signal[:MAX_LAG] = 0
        return np.fft.ifft(x.conj()*np.fft.fft(signal))[:MAX_LAG+1]

    denominator = power+ridge
    if smooth:
        denominator = np.convolve(np.pad(power, 8, mode="wrap"), np.ones(17)/17,
                                  mode="valid")+0.03*power.mean()

    def precondition(v):
        return np.fft.ifft(np.fft.fft(v, n)/denominator)[:MAX_LAG+1]

    h = np.zeros(MAX_LAG+1, complex)
    error = transpose(residual[:, 0]+1j*residual[:, 1])
    direction = precondition(error)
    product = np.vdot(error, direction).real
    for _ in range(steps):
        if product <= 1e-20:
            break
        projected = np.fft.ifft(x*np.fft.fft(direction, n))
        normal = transpose(projected)+ridge*direction
        step = product/np.vdot(direction, normal).real
        h += step*direction
        error -= step*normal
        z = precondition(error)
        new_product = np.vdot(error, z).real
        direction = z+(new_product/product)*direction
        product = new_product
    return np.column_stack((h.real, h.imag))


def correct(residual, ref, raw=None, smooth=False, steps=8):
    length = 8*UPDATE
    source = residual if raw is None else raw.astype(float)
    output = residual.copy()
    for pos in range(length+UPDATE, len(ref), UPDATE):
        left = pos-UPDATE
        right = min(pos+UPDATE, len(ref))
        history = ref[left-length:left]
        if not np.any(history):
            continue
        impulse = fit(history, source[left-length:left], smooth, steps)
        wave = ref[left-MAX_LAG:right]
        prediction = np.fft.irfft(np.fft.rfft(wave, 4096)[:, None] *
                                  np.fft.rfft(impulse, 4096, axis=0),
                                  axis=0)[MAX_LAG:len(wave)]
        old = residual[left:pos]
        if np.sum((source[left:pos]-prediction[:UPDATE])**2) <= 0.5*np.sum(old**2):
            output[pos:right] = source[pos:right]-prediction[UPDATE:]
    return output


def output_pcm(samples):
    if not np.isfinite(samples).all():
        raise ValueError("nonfinite")
    return np.clip(np.rint(samples), -32768, 32767).astype("<i2")

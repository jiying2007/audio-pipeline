/* Dual-channel spectral attenuation, fixed 50% overlap. */
#include "acoustic_spectrum.h"
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { H = SPECTRUM_HOP, N = 2*H };
typedef struct { double re, im; } bin_t;
struct acoustic_spectrum {
    bin_t work[N], roots[H];
#ifdef ACOUSTIC_FFT_SWAPS
    /* Bit reversal is an involution. Each non-fixed pair occurs once. */
    uint16_t swaps[H][2];
    unsigned swap_count;
#endif
    double window[N], previous[N], tail[H], noise[H+1];
    unsigned hold;
#ifdef ACOUSTIC_BAND_TRACK
    double common[H+1];
    int primed;
#endif
    int previous_flat;
};
_Static_assert(sizeof(acoustic_spectrum) <= 32*1024, "spectrum state budget");

size_t spectrum_state_bytes(void) { return sizeof(acoustic_spectrum); }
int spectrum_reset(acoustic_spectrum *s) {
    if (!s) return -1;
    memset(s->previous, 0, sizeof(s->previous));
    memset(s->tail, 0, sizeof(s->tail));
    memset(s->noise, 0, sizeof(s->noise));
    s->hold = 0;
#ifdef ACOUSTIC_BAND_TRACK
    memset(s->common, 0, sizeof(s->common));
    s->primed = 0;
#endif
    s->previous_flat = 0;
    return 0;
}
acoustic_spectrum *spectrum_create(void) {
    acoustic_spectrum *s = malloc(sizeof(*s));
    if (!s) return NULL;
    spectrum_reset(s);
#ifdef ACOUSTIC_FFT_SWAPS
    _Static_assert(N <= UINT16_MAX && !(N & (N-1)), "FFT index range");
    s->swap_count = 0;
    for (unsigned i = 1, j = 0; i < N; ++i) {
        unsigned bit = H;
        while (j & bit) { j ^= bit; bit >>= 1; }
        j ^= bit;
        if (i < j) {
            s->swaps[s->swap_count][0] = (uint16_t)i;
            s->swaps[s->swap_count][1] = (uint16_t)j;
            ++s->swap_count;
        }
    }
#endif
    const double pi = 3.14159265358979323846;
    for (int i = 0; i < N; ++i) s->window[i] = sin(pi*(i+0.5)/N);
    for (int i = 0; i < H; ++i)
        s->roots[i] = (bin_t){cos(2*pi*i/N), -sin(2*pi*i/N)};
    return s;
}
void spectrum_destroy(acoustic_spectrum *s) { free(s); }

static void transform(acoustic_spectrum *s, int inverse) {
    bin_t *x = s->work;
#ifdef ACOUSTIC_FFT_SWAPS
    for (unsigned k = 0; k < s->swap_count; ++k) {
        unsigned i = s->swaps[k][0], j = s->swaps[k][1];
        bin_t t = x[i]; x[i] = x[j]; x[j] = t;
    }
#else
    for (unsigned i = 1, j = 0; i < N; ++i) {
        unsigned bit = H;
        while (j & bit) { j ^= bit; bit >>= 1; }
        j ^= bit;
        if (i < j) { bin_t t = x[i]; x[i] = x[j]; x[j] = t; }
    }
#endif
    for (int width = 2; width <= N; width *= 2) {
        for (int i = 0; i < N; i += width) {
            for (int k = 0; k < width/2; ++k) {
                bin_t w = s->roots[k*(N/width)];
                if (inverse) w.im = -w.im;
                bin_t a = x[i+k], b = x[i+k+width/2];
                double re = w.re*b.re-w.im*b.im, im = w.im*b.re+w.re*b.im;
                x[i+k] = (bin_t){a.re+re, a.im+im};
                x[i+k+width/2] = (bin_t){a.re-re, a.im-im};
            }
        }
    }
}

static double energy(bin_t x) { return x.re*x.re+x.im*x.im; }

int spectrum_process(acoustic_spectrum *s, const double *pair, size_t frames, int16_t *mono) {
    if (!s || !pair || !mono || frames != H) return -1;
    uintptr_t a = (uintptr_t)pair, b = (uintptr_t)mono;
    if (a <= b ? b-a < N*sizeof(double) : a-b < H*sizeof(int16_t)) return -1;
    for (int i = 0; i < N; ++i)
        if (!isfinite(pair[i]) || fabs(pair[i]) > 1e12) return -1;

    double left = 0, right = 0, corr[5] = {0};
    for (int i = 0; i < N; ++i) {
        const double *p = i < H ? s->previous+2*i : pair+2*(i-H);
        left += p[0]*p[0];
        right += p[1]*p[1];
        if (i >= 2 && i < N-2) {
            for (int j = 0; j < 5; ++j) {
                int k = i+j-2;
                corr[j] += p[0]*(k < H ? s->previous[2*k+1] : pair[2*(k-H)+1]);
            }
        }
        double w = s->window[i]*0.5;
        s->work[i] = (bin_t){w*(p[0]+p[1]), w*(p[0]-p[1])};
    }
    double peak = corr[0];
    for (int j = 1; j < 5; ++j) peak = fmax(peak, corr[j]);
    double coherence = peak/sqrt(left*right+1.);
    transform(s, 0);
    /* Unpack two real transforms from the complex mid + i*side FFT. */
    double mid_sum = 0, side_sum = 0;
    for (int k = 0; k <= H; ++k) {
        bin_t x = s->work[k], y = s->work[(N-k)%N];
        bin_t mid = {(x.re+y.re)/2, (x.im-y.im)/2};
        bin_t side = {(x.im+y.im)/2, (y.re-x.re)/2};
        double power = energy(side);
        s->noise[k] = 0.9*s->noise[k]+0.1*power;
        side_sum += power;
        mid_sum += energy(mid);
#ifdef ACOUSTIC_BAND_TRACK
        s->common[k] = 0.9*s->common[k]+0.1*energy(mid);
#endif
        s->work[k] = mid;
    }
    double ratio = side_sum/(mid_sum+1.);
    if (ratio < 0.05) s->hold = 20;
    else if (s->hold) --s->hold;
    int flat = coherence <= 0.96 && ratio >= 0.005 && !s->hold;
#ifdef ACOUSTIC_BAND_TRACK
    /* The inverse transform rebuilds the negative frequencies below.
     * Reuse them for the gain ramp until each mirror is written. */
    int tracked = 0;
#ifdef ACOUSTIC_BAND_LIMIT
    int strict_first = H, strict = 0;
#endif
    if (flat && s->primed) {
        int first = H;
#ifdef ACOUSTIC_EARLY_BAND
        /* A diffuse interferer leaves comparable mid and side power.
         * Retain the strict test for coherent mechanical harmonics. */
        double contrast = ratio>=0.25 && ratio<=4. ? 6. : 20.;
#else
        double contrast = 20.;
#endif
        for (int k=1; k<H; ++k) {
            double m = s->common[k-1]+s->common[k]+s->common[k+1];
            double n = s->noise[k-1]+s->noise[k]+s->noise[k+1]+1.;
            s->work[N-k].re = m > 4*n ? fmin(1., (m/n-4.)/8.) : 0.;
#ifdef ACOUSTIC_BAND_LIMIT
            if (m > 20.*n) {
                if (strict_first == H) strict_first = k;
                if (k-strict_first > 4) strict = 1;
            }
#endif
            if (m > contrast*n) {
                if (first == H) first = k;
                if (k-first > 4) tracked = 1;
            }
        }
        if (tracked) flat = 0;
    }
    s->primed = 1;
#endif
#ifdef ACOUSTIC_UNIFORM
    /* Constant multiplication commutes with the inverse FFT. Retain the
     * actual previous tail even when this block switches gain regimes. */
    if (flat || coherence > 0.96 || ratio < 0.005) {
        double scale = flat ? 0.0125 : 0.5;
        for (int i = 0; i < H; ++i) {
            double dry = s->previous[2*i]+s->previous[2*i+1];
            double v = s->tail[i]+dry*scale*s->window[i]*s->window[i];
            if (flat && s->previous_flat) v = dry/80.;
            mono[i] = (int16_t)lrint(fmin(32767., fmax(-32768., v)));
            s->tail[i] = (pair[2*i]+pair[2*i+1])*scale*s->window[i+H]*s->window[i+H];
        }
        memcpy(s->previous, pair, sizeof(s->previous));
        s->previous_flat = flat;
        return 0;
    }
#endif
    for (int k = 0; k <= H; ++k) {
        bin_t x = s->work[k];
        double g = 1.;
        if (coherence <= 0.96 && ratio >= 0.005)
            g = s->hold ? fmax(0.05, 1.-2*s->noise[k]/(energy(x)+1.)) : 0.025;
#ifdef ACOUSTIC_BAND_TRACK
        if (tracked && k && k < H) {
            double lift = s->work[N-k].re;
#ifdef ACOUSTIC_BAND_LIMIT
            /* Compress provisional lift to 1/3 at most. Preserve strict pairs. */
            if (!strict) lift /= 1.+2.*lift;
#endif
            g += (1.-g)*lift;
        }
#endif
        s->work[k] = (bin_t){g*x.re, g*x.im};
        if (k && k < H) s->work[N-k] = (bin_t){g*x.re, -g*x.im};
    }
    transform(s, 1);
    for (int i = 0; i < H; ++i) {
        double v = s->work[i].re*s->window[i]/N+s->tail[i];
        /* Equal flat gains on overlapping sine windows: sin² + cos² = 1.
         * Reconstruct the exact mid/40 before rounding, without FFT drift. */
        if (flat && s->previous_flat)
            v = (s->previous[2*i]+s->previous[2*i+1])/80.;
        mono[i] = (int16_t)lrint(fmin(32767., fmax(-32768., v)));
        s->tail[i] = s->work[i+H].re*s->window[i+H]/N;
    }
    memcpy(s->previous, pair, sizeof(s->previous));
    s->previous_flat = flat;
    return 0;
}

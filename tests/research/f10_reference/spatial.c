/* ONLINE-20. Private, externally calibrated, bounded history. */
#include "spatial.h"
#include <math.h>
#include <string.h>

#if defined(F10_OFFLINE_CAL) && !defined(F10_QUARTER_TABLE)
_Static_assert(sizeof(f10_spatial_t) <= 81920, "offline calibration state exceeded");
#else
_Static_assert(sizeof(f10_spatial_t) <= 65536, "spatial state budget exceeded");
#endif

int f10_spatial_init(f10_spatial_t *s, const float quiet[161]) {
    if (!s || !quiet) return -1;
    for (int k = 0; k < 161; ++k)
        if (!isfinite(quiet[k]) || quiet[k] < 0) return -1;
    memset(s, 0, sizeof(*s));
    memcpy(s->quiet, quiet+20, sizeof(s->quiet));
#ifdef F10_QUARTER_TABLE
    for (int i = 0; i <= 160; ++i)
        s->quadrant[i] = sin(3.14159265358979323846*i/320);
#else
    for (int i = 0; i < 320; ++i) {
        const double phase = 3.14159265358979323846*i/320;
        s->window[i] = (float)sin(phase);
#ifdef F10_WIDE_FORWARD
        s->analysis_window[i] = sin(phase);
        s->roots[i] = (f10_complex64_t){cos(2*phase), -sin(2*phase)};
#endif
        s->twiddle[i] = (ap_complex_t){(float)cos(2*phase), (float)-sin(2*phase)};
    }
#endif
    return 0;
}

#ifdef F10_QUARTER_TABLE
/* Half-cycle window indexed from 0 through 319. */
static double analysis_window(const f10_spatial_t *s, int i) {
    return s->quadrant[i <= 160 ? i : 320-i];
}

static f10_complex64_t root64(const f10_spatial_t *s, int i) {
    const int t = 2*(i%80);
    const double a = s->quadrant[t], b = s->quadrant[160-t];
    switch (i/80) {
        case 0: return (f10_complex64_t){b,-a};
        case 1: return (f10_complex64_t){-a,-b};
        case 2: return (f10_complex64_t){-b,a};
        default: return (f10_complex64_t){a,b};
    }
}
#elif defined(F10_WIDE_FORWARD)
static double analysis_window(const f10_spatial_t *s, int i) { return s->analysis_window[i]; }
static f10_complex64_t root64(const f10_spatial_t *s, int i) { return s->roots[i]; }
#endif

static ap_complex_t root32(const f10_spatial_t *s, int i) {
#ifdef F10_QUARTER_TABLE
    const f10_complex64_t w = root64(s, i);
    return (ap_complex_t){(float)w.re, (float)w.im};
#else
    return s->twiddle[i];
#endif
}

static float synthesis_window(const f10_spatial_t *s, int i) {
#ifdef F10_QUARTER_TABLE
    return (float)analysis_window(s, i);
#else
    return s->window[i];
#endif
}

/* DIT: split n=5m+r, then combine five 64-point FFTs. */
static void transform(f10_spatial_t *s, int inverse) {
    for (int r = 0; r < 5; ++r) {
        ap_complex_t *block = s->work+64*r;
        for (int m = 0; m < 64; ++m) {
            block[m] = s->data[5*m+r];
            if (inverse) block[m].im = -block[m].im;
        }
        ap_fft(block, 64, 0);
    }
    for (int k = 0; k < 320; ++k) {
        ap_complex_t y = s->work[k%64];
#ifdef F10_WIDE_RADIX
        if (!inverse) {
            double re = y.re, im = y.im;
            for (int r = 1; r < 5; ++r) {
                const ap_complex_t x = s->work[64*r+k%64], w = s->twiddle[(k*r)%320];
                re += (double)x.re*w.re-(double)x.im*w.im;
                im += (double)x.re*w.im+(double)x.im*w.re;
            }
            s->data[k] = (ap_complex_t){(float)re, (float)im};
            continue;
        }
#endif
        for (int r = 1; r < 5; ++r) {
            const ap_complex_t x = s->work[64*r+k%64], w = root32(s, (k*r)%320);
            y.re += x.re*w.re-x.im*w.im;
            y.im += x.re*w.im+x.im*w.re;
        }
        if (inverse) {
            y.re /= 320;
            y.im /= -320;
        }
        s->data[k] = y;
    }
}

#ifdef F10_WIDE_FORWARD
static f10_complex64_t multiply64(f10_complex64_t x, f10_complex64_t w) {
    return (f10_complex64_t){x.re*w.re-x.im*w.im, x.re*w.im+x.im*w.re};
}

static void analyze64(f10_spatial_t *s, const float *hop) {
    for (int r = 0; r < 5; ++r) {
        f10_complex64_t *block = s->forward+64*r;
        for (unsigned m = 0; m < 64; ++m) {
            unsigned reverse = 0;
            for (int bit = 0; bit < 6; ++bit)
                reverse = 2*reverse+((m >> bit)&1u);
            const int i = 5*(int)m+r;
            const float *x = (i < 160 ? s->previous : hop)+2*(i%160);
            const double w = analysis_window(s, i);
            block[reverse] = (f10_complex64_t){x[0]*w, x[1]*w};
        }
        for (int n = 2; n <= 64; n *= 2) {
            for (int start = 0; start < 64; start += n) {
                for (int j = 0; j < n/2; ++j) {
                    const int a = start+j, b = a+n/2;
                    const f10_complex64_t x = block[a];
                    const f10_complex64_t y = multiply64(block[b], root64(s, j*(320/n)));
                    block[a] = (f10_complex64_t){x.re+y.re, x.im+y.im};
                    block[b] = (f10_complex64_t){x.re-y.re, x.im-y.im};
                }
            }
        }
    }
    for (int k = 0; k < 320; ++k) {
        f10_complex64_t y = s->forward[k%64];
        for (int r = 1; r < 5; ++r) {
            const f10_complex64_t z = multiply64(s->forward[64*r+k%64], root64(s, (k*r)%320));
            y.re += z.re;
            y.im += z.im;
        }
        s->data[k] = (ap_complex_t){(float)y.re, (float)y.im};
    }
}
#endif

static void sift(float *a, int i, int n) {
    while (2*i+1 < n) {
        int j = 2*i+1;
        if (j+1 < n && a[j] < a[j+1]) ++j;
        if (a[i] >= a[j]) break;
        const float tmp = a[i];
        a[i] = a[j];
        a[j] = tmp;
        i = j;
    }
}

/* Pop only through the median. No libc sort or dynamic storage. */
static float median(float *a, int n) {
    for (int i = n/2-1; i >= 0; --i) sift(a, i, n);
    for (int i = n-1; i > n/2; --i) {
        a[0] = a[i];
        sift(a, 0, i);
    }
    const float upper = a[0];
    if (n%2) return upper;
    a[0] = a[n/2];
    sift(a, 0, n/2);
    return (upper+a[0])*.5f;
}

static float power(ap_complex_t z) {
    return z.re*z.re+z.im*z.im;
}

static void process_bins(f10_spatial_t *s) {
    double total = 0, noise = 0;
    const unsigned n = s->count < 101 ? s->count+1 : 101;
    for (int k = 20; k < 150; ++k) {
        const int j = k-20;
        const ap_complex_t a = s->data[k], b = s->data[320-k];
        const ap_complex_t x = {0.5f*(a.re+b.re), 0.5f*(a.im-b.im)};
        const ap_complex_t y = {0.5f*(a.im+b.im), 0.5f*(b.re-a.re)};
        const float p = power(x);
        f10_power_t *h = s->history[j];
#ifdef F10_CENTER_POWER
        const float center = s->quiet[j], remainder = 0;
#else
        const float center = 0, remainder = s->quiet[j];
#endif
        s->data[k] = x;
        if (k < 68) {
            const float v = .5f*(p+power(y));
            if (s->count == 101) s->sum[j] -= unpack_power(h[s->pos]);
            h[s->pos] = pack_power(v-center);
            /* Re-sum on wrap to bound long-stream accumulation error. */
            if (!s->pos) {
                s->sum[j] = 0;
                for (unsigned i = 0; i < n; ++i) s->sum[j] += unpack_power(h[i]);
            } else {
                s->sum[j] += unpack_power(h[s->pos]);
            }
            total += p;
            noise += fmax(s->sum[j]/n-remainder, 0.);
        } else {
#ifdef F10_WIDE_DIFF
            const double dr = .5*((double)a.re+b.re-a.im-b.im);
            const double di = .5*((double)a.im-b.im-b.re+a.re);
            h[s->pos] = pack_power((float)(.5*(dr*dr+di*di))-center);
#else
            const ap_complex_t diff = {x.re-y.re, x.im-y.im};
            h[s->pos] = pack_power(.5f*power(diff)-center);
#endif
#ifdef F10_PACKED_POWER
            for (unsigned i = 0; i < n; ++i) s->scratch[i] = unpack_power(h[i]);
#else
            memcpy(s->scratch, h, n*sizeof(float));
#endif
            const float estimate = fmaxf(median(s->scratch, (int)n)-remainder, 0);
            const float delta = fmaxf(.5f, p/fmaxf(p+estimate, 1e-15f))-1;
            s->data[k] = (ap_complex_t){x.re*delta, x.im*delta};
        }
    }
    const float delta = (float)(fmax(.5, (total-noise)/fmax(total, 1e-15))-1);
    for (int k = 0; k <= 160; ++k) {
        if (k < 20 || k >= 150) s->data[k] = (ap_complex_t){0,0};
        else if (k < 68) {
            s->data[k].re *= delta;
            s->data[k].im *= delta;
        }
        if (k && k != 160)
            s->data[320-k] = (ap_complex_t){s->data[k].re, -s->data[k].im};
    }
    s->count = n;
    s->pos = (s->pos+1)%101;
}

int f10_spatial_process(f10_spatial_t *s, const float hop[320], int active, float output[160]) {
    if (!s || !hop || !output || (active != 0 && active != 1)) return -1;
    for (int i = 0; i < 320; ++i)
        if (!isfinite(hop[i]) || fabsf(hop[i]) > 65536) return -1;
    if (active) {
#ifdef F10_WIDE_FORWARD
        analyze64(s, hop);
#else
        for (int i = 0; i < 320; ++i) {
            const float *x = (i < 160 ? s->previous : hop)+2*(i%160);
            s->data[i] = (ap_complex_t){x[0]*s->window[i], x[1]*s->window[i]};
        }
        transform(s, 0);
#endif
        process_bins(s);
        transform(s, 1);
    } else {
        s->count = s->pos = 0;
    }
    for (int i = 0; i < 160; ++i) {
        output[i] = s->previous[2*i]+s->tail[i]+(active ? s->data[i].re*synthesis_window(s,i) : 0);
        s->tail[i] = active ? s->data[i+160].re*synthesis_window(s,i+160) : 0;
    }
    memcpy(s->previous, hop, sizeof(s->previous));
    return 0;
}

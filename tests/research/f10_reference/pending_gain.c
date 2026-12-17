/* Research only. Input records are one mono postfilter hop, then one render hop. */
#include "dsp/ap_dsp.h"
#include <math.h>
#include <stdint.h>
#include <float.h>
#include <stdio.h>
#include <string.h>
#ifdef AP_F10_LIBRARY
#include "f10_guard.h"
#include <stdlib.h>
#endif

enum { HOP = 256, BINS = 257, HISTORY = 32 };

#ifdef AP_FE533
#ifndef AP_FE528
#error "AP_FE533 requires AP_FE528"
#endif
/* Append raw left and right hops after mono and render. */
enum { CHANNELS = 4 };
static double spatial_weight(const int16_t *a, const int16_t *b) {
    double side = 0, mid = 1;
    for (int i = 1; i < HOP; ++i) {
        double da = a[i]-a[i-1], db = b[i]-b[i-1];
        side += (da-db)*(da-db);
        mid += (da+db)*(da+db);
    }
    return fmin(1., side/mid);
}
#else
enum { CHANNELS = 2 };
#endif

#if defined(AP_FE528) && !defined(AP_FE522)
#error "AP_FE528 requires AP_FE522"
#endif

#ifdef AP_FE_HISTORY_BITS
#if AP_FE_HISTORY_BITS != 24 && AP_FE_HISTORY_BITS != 16
#error "History precision must be 16 or 24"
#endif
_Static_assert(sizeof(float) == 4 && FLT_RADIX == 2 && FLT_MANT_DIG == 24 &&
               FLT_MAX_EXP == 128, "binary32 required");
enum { BYTES = AP_FE_HISTORY_BITS/8, DROP = 32-AP_FE_HISTORY_BITS };
typedef struct { uint8_t bytes[BYTES]; } history_power;

static history_power store_power(float value) {
    uint32_t bits;
    memcpy(&bits, &value, sizeof(bits));
    /* Round nonnegative finite powers to nearest, ties to even. */
    bits += ((1u << (DROP-1))-1u) + ((bits >> DROP) & 1u);
    history_power result;
    for (int i = 0; i < BYTES; ++i)
        result.bytes[i] = (uint8_t)(bits >> (DROP+8*i));
    return result;
}

static float load_power(history_power value) {
    uint32_t bits = 0;
    for (int i = 0; i < BYTES; ++i)
        bits |= (uint32_t)value.bytes[i] << (DROP+8*i);
    float f;
    memcpy(&f, &bits, sizeof(f));
    return f;
}
#else
typedef float history_power;
static float store_power(float value) { return value; }
static float load_power(history_power value) { return value; }
#endif

typedef struct f10_guard {
    ap_complex_t work[2*HOP];
    float window[HOP], taper[2*HOP];
    history_power spectra[HISTORY][BINS];
    double energy[HISTORY];
    float crest[HISTORY];
    unsigned spectra_count, spectra_pos, count, pos;
    int16_t previous[HOP], buffered[HOP];
    int ready;
    float gain;
#ifdef AP_FE533
    double spatial[2];
#endif
#ifdef AP_FE522
#ifndef AP_FE512
#error "AP_FE522 requires the FE-512 detector"
#endif
    unsigned protection;
#endif
#ifdef AP_FE510
    float short_history[HISTORY][53];
    double total[HISTORY];
    uint8_t active[51];
    unsigned short_pos, short_count;
#endif
} guard_t;

_Static_assert(sizeof(guard_t) <= 48*1024, "state budget");

static void init(guard_t *g) {
    memset(g, 0, sizeof(*g));
    g->gain = 1;
    for (int i = 0; i < 2*HOP; ++i) {
        double phase = 6.283185307179586*i;
        g->taper[i] = (float)(0.5-0.5*cos(phase/(2*HOP-1)));
        if (i < HOP) g->window[i] = (float)(0.5-0.5*cos(phase/(HOP-1)));
    }
}

static float bin_power(ap_complex_t z) {
    return z.re*z.re + z.im*z.im;
}

#ifdef AP_FE512
#ifndef AP_FE510
#error "AP_FE512 requires the FE-510 gate"
#endif
#include "learned_weights.h"

/* Match descriptors() in f10_learned_guard.py. No extra history or FFT. */
static double learned_score(const ap_complex_t *spectrum, const double *base, double total) {
    double x[26], all = 0, high = 0, high_base = 0;
    const double floor_power = fmax(1., total*1e-5);
    for (int k = 0; k < BINS; ++k) {
        double p = bin_power(spectrum[k]);
        all += p;
        if (k >= 40 && k < 124) {
            high += p;
            high_base += base[k];
        }
    }
    for (int j = 0; j < 12; ++j) {
        double sum = 0, normal = floor_power, peak = 0;
        for (int k = 4+10*j; k < 14+10*j; ++k) {
            double p = bin_power(spectrum[k]);
            sum += p;
            normal += base[k];
            peak = fmax(peak, p/(base[k]+floor_power));
        }
        x[j] = log1p(sum/normal);
        x[j+12] = log1p(peak);
    }
    x[24] = log1p(all/(total+1));
    x[25] = log1p(high/(high_base+1));
    double hidden[12];
    for (int j = 0; j < 12; ++j) hidden[j] = fe512_b[j];
    for (int k = 0; k < 26; ++k) {
        double value = (x[k]-fe512_mean[k])/fe512_scale[k];
        for (int j = 0; j < 12; ++j) hidden[j] += value*fe512_w[k][j];
    }
    double logit = fe512_c;
    for (int j = 0; j < 12; ++j) logit += tanh(hidden[j])*fe512_v[j];
    return logit;
}
#endif

static int transient(guard_t *g, const int16_t *y) {
    if (!g->ready) return 0;
    for (int k = 0; k < 2*HOP; ++k) {
        int16_t sample = k < HOP ? g->previous[k] : y[k-HOP];
        g->work[k] = (ap_complex_t){sample*g->taper[k], 0};
    }
    ap_fft(g->work, 2*HOP, 0);
    int detected = 0;
    if (g->spectra_count == HISTORY) {
        double mean[BINS] = {0}, total = 0;
        for (int j = 0; j < HISTORY; ++j)
            for (int k = 0; k < BINS; ++k)
                mean[k] += load_power(g->spectra[j][k])/HISTORY;
        for (int k = 0; k < BINS; ++k) total += mean[k];
        for (int k = 0; k < BINS; ++k) {
            double p = bin_power(g->work[k]);
            if (p > 12*mean[k] && p > 0.01*total) detected = 1;
        }
#ifdef AP_FE512
#ifdef AP_FE522
        double score = learned_score(g->work, mean, total);
        if (score > fe512_threshold) detected = 1;
        else if (score > 0) g->protection = 5;
#else
        if (!detected) detected = learned_score(g->work, mean, total) > fe512_threshold;
#endif
#endif
    } else {
        ++g->spectra_count;
    }
    for (int k = 0; k < BINS; ++k)
        g->spectra[g->spectra_pos][k] = store_power(bin_power(g->work[k]));
    g->spectra_pos = (g->spectra_pos+1)%HISTORY;
    return detected;
}

static void insert(double *a, int n, double v) {
    while (n && a[n-1] > v) {
        a[n] = a[n-1];
        --n;
    }
    a[n] = v;
}

#ifdef AP_FE510
/* Leave the short spectrum in work for the stationarity check. */
static int short_trigger(guard_t *g, const int16_t *y) {
    for (int i = 0; i < HOP; ++i)
        g->work[i] = (ap_complex_t){y[i]*g->window[i], 0};
    ap_fft(g->work, HOP, 0);
    if (!g->ready) return 0;
    int detected = 0;
    if (g->short_count == HISTORY) {
        double mean[53] = {0}, total = 0;
        for (int j = 0; j < HISTORY; ++j) {
            total += g->total[j]/HISTORY;
            for (int k = 0; k < 53; ++k)
                mean[k] += g->short_history[j][k]/HISTORY;
        }
        for (int k = 0; k < 51; ++k) {
            double baseline = mean[k]+mean[k+1]+mean[k+2];
            double p = 0;
            for (int j = 0; j < 3; ++j) p += bin_power(g->work[5+k+j]);
            int active = p > 5*baseline && p > 0.001*total;
            if (active && (g->active[k] || p > 8*baseline)) detected = 1;
            g->active[k] = (uint8_t)active;
        }
    } else {
        ++g->short_count;
    }
    double sum = 0;
    for (int k = 0; k <= HOP/2; ++k) sum += bin_power(g->work[k]);
    g->total[g->short_pos] = sum;
    for (int k = 0; k < 53; ++k)
        g->short_history[g->short_pos][k] = bin_power(g->work[k+5]);
    g->short_pos = (g->short_pos+1)%HISTORY;
    return detected;
}
#endif

static int steady(guard_t *g, const int16_t *y, const int16_t *ref) {
    double e = 0, sum = 0, peak = 0;
    for (int i = 0; i < HOP; ++i) {
        if (ref[i]) {
            g->count = 0;
            return 0;
        }
        e += (double)y[i]*y[i];
#ifndef AP_FE510
        g->work[i] = (ap_complex_t){y[i]*g->window[i], 0};
#endif
    }
#ifndef AP_FE510
    ap_fft(g->work, HOP, 0);
#endif
    for (int i = 0; i <= HOP/2; ++i) {
        double p = bin_power(g->work[i]);
        sum += p;
        if (p > peak) peak = p;
    }
    if (!sum) {
        g->count = 0;
        return 0;
    }
    g->energy[g->pos] = e;
    g->crest[g->pos] = (float)(peak/fmax(1., sum));
    g->pos = (g->pos+1)%HISTORY;
    if (g->count < HISTORY) ++g->count;
    if (g->count < HISTORY) return 0;
    double energies[HISTORY], peaks[HISTORY];
    for (int i = 0; i < HISTORY; ++i) {
        insert(energies, i, g->energy[i]);
        insert(peaks, i, g->crest[i]);
    }
    return energies[28] < 2.51188643150958*energies[3] && peaks[15]+peaks[16] < 0.6;
}

static void process(guard_t *g, const int16_t *y, const int16_t *ref, int16_t *out) {
    int restore = transient(g, y);
#ifdef AP_FE510
    restore |= short_trigger(g, y);
#endif
    memcpy(out, restore ? g->previous : g->buffered, sizeof(g->previous));
#ifdef AP_FE522
    /* A newer weak trigger always dominates an older, fading window. */
    for (int i = 0; i < HOP; ++i) {
        int16_t dry = g->previous[i];
        if (g->protection >= 4) out[i] = dry;
        else if (g->protection) {
            unsigned offset = (3-g->protection)*HOP+i;
            double weight = 1.0-offset/(3.0*HOP-1);
            out[i] = (int16_t)lrint(weight*dry+(1-weight)*out[i]);
        }
#ifndef AP_FE528
        out[i] = (int16_t)lrint((2.0*out[i]+dry)/3.0);
#endif
    }
#ifdef AP_FE528
    /* Preserve the original left difference before overwriting this hop. */
    int left = g->previous[0]-out[0];
#ifdef AP_FE533
    int last_sum = 0;
#endif
    for (int i = 0; i < HOP; ++i) {
        int center = g->previous[i]-out[i];
        int right = i+1 < HOP ? g->previous[i+1]-out[i+1] : center;
#ifdef AP_FE533
        int sum = left+2*center+right;
        int next = i+2 < HOP ? g->previous[i+2]-out[i+2] : right;
        int next_sum = i+1 < HOP ? center+2*right+next : sum;
        if (!i) last_sum = sum;
        double delta = sum/4.0+g->spatial[0]*(last_sum-2*sum+next_sum)/16.0;
        long sample = lrint(out[i]+delta/3.0);
        last_sum = sum;
#else
        long sample = lrint(out[i]+(left+2*center+right)/12.0);
#endif
        out[i] = (int16_t)(sample > INT16_MAX ? INT16_MAX :
                           sample < INT16_MIN ? INT16_MIN : sample);
        left = center;
    }
#endif
    if (g->protection) --g->protection;
#endif
    if (restore) {
        g->count = 0;
        g->gain = 1;
    }
    float target = !restore && steady(g, y, ref) ? g->gain+0.2f*(0.2f-g->gain) : 1.f;
    for (int i = 0; i < HOP; ++i) {
        float gain = g->gain+(target-g->gain)*i/(HOP-1);
        g->buffered[i] = (int16_t)lrintf(y[i]*gain);
    }
    memcpy(g->previous, y, sizeof(g->previous));
    g->gain = target;
    g->ready = 1;
}

static void run_hop(guard_t *g, const int16_t *mono, const int16_t *render,
                    const int16_t *left, const int16_t *right, int16_t *out) {
    process(g, mono, render, out);
#ifdef AP_FE533
    g->spatial[0] = g->spatial[1];
    g->spatial[1] = spatial_weight(left, right);
#else
    (void)left;
    (void)right;
#endif
}

#ifdef AP_F10_LIBRARY
_Static_assert((int)F10_HOP == (int)HOP, "hop mismatch");

f10_guard *f10_create(void) {
    guard_t *g = malloc(sizeof(*g));
    if (g) init(g);
    return g;
}

void f10_destroy(f10_guard *g) { free(g); }
size_t f10_state_bytes(void) { return sizeof(guard_t); }
int f10_spatial_enabled(void) { return CHANNELS == 4; }

int f10_reset(f10_guard *g) {
    if (!g) return -1;
    init(g);
    return 0;
}

static int overlaps(const int16_t *input, int16_t *output) {
    uintptr_t a = (uintptr_t)input, b = (uintptr_t)output;
    return (a > b ? a-b : b-a) < HOP*sizeof(*output);
}

int f10_process(f10_guard *g, const int16_t *mono, const int16_t *render,
                const int16_t *left, const int16_t *right, int16_t *output,
                size_t samples) {
    if (!g || !mono || !render || !output || samples != HOP ||
        overlaps(mono, output) || overlaps(render, output)) return -1;
    if (f10_spatial_enabled()) {
        if (!left || !right || overlaps(left, output) || overlaps(right, output)) return -1;
    } else if (left || right) return -1;
    run_hop(g, mono, render, left, right, output);
    return 0;
}
#else
int main(void) {
    static guard_t guard;
    int16_t in[CHANNELS*HOP], out[HOP];
    init(&guard);
    fprintf(stderr, "state=%zu\n", sizeof(guard));
    for (;;) {
        size_t bytes = fread(in, 1, sizeof(in), stdin);
        if (ferror(stdin)) return 1;
        if (!bytes) break;
        if (bytes != sizeof(in)) return 2;
#ifdef AP_FE533
        run_hop(&guard, in, in+HOP, in+2*HOP, in+3*HOP, out);
#else
        run_hop(&guard, in, in+HOP, NULL, NULL, out);
#endif
        if (fwrite(out, 1, sizeof(out), stdout) != sizeof(out)) return 3;
    }
    return fflush(stdout) != 0;
}
#endif

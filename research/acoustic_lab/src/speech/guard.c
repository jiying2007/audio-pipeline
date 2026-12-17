#include "dsp/ap_dsp.h"
#include <math.h>
#include <stdint.h>
#include <float.h>
#include <string.h>
#include "acoustic_guard.h"
#include <stdlib.h>

enum { HOP = 256, BINS = 257, HISTORY = 32 };
#ifdef ACOUSTIC_SHORT_BLOCKS
enum { BLOCK_HOPS = 8, SHORT_BLOCKS = HISTORY / BLOCK_HOPS };
_Static_assert(HISTORY % BLOCK_HOPS == 0, "incomplete history block");
#endif

#ifdef ACOUSTIC_SPATIAL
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

_Static_assert(sizeof(float) == 4 && FLT_RADIX == 2 && FLT_MANT_DIG == 24 &&
               FLT_MAX_EXP == 128, "binary32 required");
enum { BYTES = 3, DROP = 8 };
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

typedef struct acoustic_guard {
    ap_complex_t work[2*HOP];
    float window[HOP], taper[2*HOP];
    history_power spectra[HISTORY][BINS];
#ifdef ACOUSTIC_ROLLING
    double mean[BINS];
#endif
    double energy[HISTORY];
    float crest[HISTORY];
#ifdef ACOUSTIC_SORTED_NOISE
    double sorted_energy[HISTORY], sorted_crest[HISTORY];
#endif
    unsigned spectra_count, spectra_pos, count, pos;
    int16_t previous[HOP], buffered[HOP];
    int ready;
#ifdef ACOUSTIC_TEMPORAL_PRIOR
    int filled, recover_prior;
    double past[52];
#endif
#ifdef ACOUSTIC_ONSET
    int previous_hint;
#ifdef ACOUSTIC_EVIDENCE
    double previous_score;
#endif
#endif
    float gain;
#ifdef ACOUSTIC_RESERVE
    double dry_power, wet_power;
#endif
#ifdef ACOUSTIC_SPATIAL
    double spatial[2];
#endif
    unsigned protection;
#ifdef ACOUSTIC_DETAIL
    int novel;
#endif
    float short_history[HISTORY][53];
#ifdef ACOUSTIC_SHORT_BLOCKS
    double short_sum[SHORT_BLOCKS][53];
#endif
    double total[HISTORY];
    uint8_t active[51];
    unsigned short_pos, short_count;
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

#include "learned_weights.h"

#ifdef ACOUSTIC_TEMPORAL_PRIOR
#ifdef ACOUSTIC_PACKED_PRIOR
#include "packed_prior.h"
#else
#include "temporal_prior.h"
#endif

static void update_prior(guard_t *g, const double x[26]) {
    /* Wait for two actual frames of context. Use the logit directly,
     * with no sigmoid or extra FFT in the real-time path. */
    g->recover_prior = 0;
    if (g->filled < 2) {
        ++g->filled;
    } else if (memcmp(g->previous, g->buffered, sizeof(g->previous))) {
        /* Restoring a dry buffer would change nothing. Still advance
         * feature history on every hop, including dry ones. */
        double h[16];
#ifdef ACOUSTIC_PACKED_PRIOR
        memset(h, 0, sizeof(h));
#else
        memcpy(h, prior_b, sizeof(h));
#endif
        for (int k = 0; k < 78; ++k) {
            double value = k < 26 ? x[k] : g->past[k-26];
            for (int j = 0; j < 16; ++j) h[j] += value*prior_w[k][j];
        }
        double z = prior_c;
#ifdef ACOUSTIC_PACKED_PRIOR
        for (int j = 0; j < 16; ++j)
            z += tanh(prior_b[j]+h[j]*prior_scale[j])*prior_r[j];
#else
        for (int j = 0; j < 16; ++j) z += tanh(h[j])*prior_r[j];
#endif
        g->recover_prior = z > 1.5;
    }
    memcpy(g->past+26, g->past, 26*sizeof(double));
    memcpy(g->past, x, 26*sizeof(double));
}
#endif

static double learned_score(guard_t *g, const double *base, double total) {
    const ap_complex_t *spectrum = g->work;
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
#ifdef ACOUSTIC_TEMPORAL_PRIOR
    update_prior(g, x);
#endif
    double hidden[12];
    for (int j = 0; j < 12; ++j) hidden[j] = detector_b[j];
    for (int k = 0; k < 26; ++k) {
        double value = (x[k]-detector_mean[k])/detector_scale[k];
        for (int j = 0; j < 12; ++j) hidden[j] += value*detector_w[k][j];
    }
    double logit = detector_c;
    for (int j = 0; j < 12; ++j) logit += tanh(hidden[j])*detector_v[j];
    return logit;
}

static int transient(guard_t *g, const int16_t *y) {
    if (!g->ready) return 0;
    for (int k = 0; k < 2*HOP; ++k) {
        int16_t sample = k < HOP ? g->previous[k] : y[k-HOP];
        g->work[k] = (ap_complex_t){sample*g->taper[k], 0};
    }
    ap_fft(g->work, 2*HOP, 0);
    int detected = 0;
    if (g->spectra_count == HISTORY) {
        double total = 0;
#ifdef ACOUSTIC_ROLLING
        const double *mean = g->mean;
#else
        double mean[BINS] = {0};
        for (int j = 0; j < HISTORY; ++j)
            for (int k = 0; k < BINS; ++k)
                mean[k] += load_power(g->spectra[j][k])/HISTORY;
#endif
        for (int k = 0; k < BINS; ++k) total += mean[k];
        for (int k = 0; k < BINS; ++k) {
            double p = bin_power(g->work[k]);
            if (p > 12*mean[k] && p > 0.01*total) detected = 1;
        }
        double score = learned_score(g, mean, total);
#ifdef ACOUSTIC_DETAIL
        g->novel=score>-1.0;
#endif
        if (score > detector_threshold) detected = 1;
        else if (score > 0) g->protection = 5;
#ifdef ACOUSTIC_ONSET
        /* Two consecutive hints protect the buffered onset without
         * resetting the steady-noise estimator or extending latency. */
#ifdef ACOUSTIC_EVIDENCE
        if (g->previous_hint && score > -1.0 && score + g->previous_score > -1.5 &&
            g->protection < 5) g->protection = 5;
        g->previous_hint = score > -0.75;
        g->previous_score = score;
#else
        int hint = score > -0.75;
        if (g->previous_hint && hint && g->protection < 5) g->protection = 5;
        g->previous_hint = hint;
#endif
#endif
    } else {
        ++g->spectra_count;
    }
    for (int k = 0; k < BINS; ++k) {
        history_power *slot = &g->spectra[g->spectra_pos][k];
        history_power next = store_power(bin_power(g->work[k]));
#ifdef ACOUSTIC_ROLLING
        double removed = load_power(*slot)/HISTORY;
        double remain = g->mean[k]-removed;
        *slot = next;
        /* Stagger the exact refresh across hops. Refresh immediately when
         * subtracting a loud outgoing frame exposes a quiet noise floor. */
        if ((unsigned)(k%HISTORY)==g->spectra_pos || remain<removed*1e-6) {
            double sum = 0;
            for (int j = 0; j < HISTORY; ++j)
                sum += load_power(g->spectra[j][k])/HISTORY;
            g->mean[k] = sum;
        } else {
            g->mean[k] = remain+load_power(next)/HISTORY;
        }
#else
        *slot = next;
#endif
    }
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

#ifdef ACOUSTIC_SORTED_NOISE
/* The outgoing value is a copy of a ring entry. With duplicates, replacing
 * any one equal entry preserves the same multiset. */
static void replace_sorted(double *a, double old, double value) {
    int i = 0;
    while (i < HISTORY-1 && a[i] < old) ++i;
    while (i < HISTORY-1 && a[i+1] < value) {
        a[i] = a[i+1];
        ++i;
    }
    insert(a, i, value);
}
#endif

enum { RESET_NOISE_HISTORY = 1, RESTORE_BUFFER_ONLY = 2 };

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
#ifndef ACOUSTIC_SHORT_BLOCKS
            for (int k = 0; k < 53; ++k)
                mean[k] += g->short_history[j][k]/HISTORY;
#endif
        }
#ifdef ACOUSTIC_SHORT_BLOCKS
        for (int j = 0; j < SHORT_BLOCKS; ++j)
            for (int k = 0; k < 53; ++k)
                mean[k] += g->short_sum[j][k]/HISTORY;
#endif
#ifdef ACOUSTIC_PEAK_PAIR
#ifdef ACOUSTIC_PAIR_FADE
        /* Only the final release hop is close to full attenuation. */
#ifdef ACOUSTIC_FADE_SENSITIVITY
        const double pair_ratio = g->protection == 1 ? 2.25 : 3.5;
#else
        const double pair_ratio = g->protection == 1 ? 2.5 : 3.5;
#endif
#else
        const double pair_ratio = 3.5;
#endif
        int first = -1;
#endif
        for (int k = 0; k < 51; ++k) {
            double baseline = mean[k]+mean[k+1]+mean[k+2];
            double p = 0;
            for (int j = 0; j < 3; ++j) p += bin_power(g->work[5+k+j]);
#ifdef ACOUSTIC_PEAK_PAIR
#ifdef ACOUSTIC_BAND_PERSIST
            /* The previous spectrum belongs to the buffered hop. Test
             * both against the same floor without extending protection. */
            double floor_power = fmax(3.5*baseline, 0.001*total);
            if (p > floor_power) {
                unsigned last = (g->short_pos+HISTORY-1)%HISTORY;
                const float *prev = &g->short_history[last][k];
                if ((double)prev[0]+prev[1]+prev[2] > floor_power)
                    detected |= RESTORE_BUFFER_ONLY;
            }
#endif
            /* Only reinforce a fading speech window. A peak pair alone must
             * not open the guard on stationary background noise. */
            if (p > pair_ratio*baseline && p > 0.001*total) {
                if (first < 0) first = k;
                if (k-first >= 4 && g->protection) detected |= RESTORE_BUFFER_ONLY;
            }
#endif
            int active = p > 5*baseline && p > 0.001*total;
            if (active && (g->active[k] || p > 8*baseline)) detected |= RESET_NOISE_HISTORY;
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
#ifdef ACOUSTIC_SHORT_BLOCKS
    /* Rebuild the overwritten block from its samples. Subtracting old
     * peaks from an indefinite running sum can erase quiet neighbours. */
    unsigned block = g->short_pos/BLOCK_HOPS;
    double *partial = g->short_sum[block];
    memset(partial, 0, sizeof(g->short_sum[block]));
    for (int j = 0; j < BLOCK_HOPS; ++j)
        for (int k = 0; k < 53; ++k)
            partial[k] += g->short_history[block*BLOCK_HOPS+j][k];
#endif
    g->short_pos = (g->short_pos+1)%HISTORY;
    return detected;
}

static int steady(guard_t *g, const int16_t *y, const int16_t *ref) {
    double e = 0, sum = 0, peak = 0;
    for (int i = 0; i < HOP; ++i) {
        if (ref[i]) {
            g->count = 0;
            return 0;
        }
        e += (double)y[i]*y[i];
    }
    for (int i = 0; i <= HOP/2; ++i) {
        double p = bin_power(g->work[i]);
        sum += p;
        if (p > peak) peak = p;
    }
    if (!sum) {
        g->count = 0;
        return 0;
    }
    float crest = (float)(peak/fmax(1., sum));
#ifdef ACOUSTIC_SORTED_NOISE
    int full = g->count == HISTORY;
    if (full) {
        replace_sorted(g->sorted_energy, g->energy[g->pos], e);
        replace_sorted(g->sorted_crest, g->crest[g->pos], crest);
    }
#endif
    g->energy[g->pos] = e;
    g->crest[g->pos] = crest;
    g->pos = (g->pos+1)%HISTORY;
    if (g->count < HISTORY) ++g->count;
    if (g->count < HISTORY) return 0;
#ifdef ACOUSTIC_SORTED_NOISE
    double *energies = g->sorted_energy, *peaks = g->sorted_crest;
    /* Rebuild once on refilling after any partial or complete reset. */
    if (!full)
#else
    double energies[HISTORY], peaks[HISTORY];
#endif
    {
        for (int i = 0; i < HISTORY; ++i) {
            insert(energies, i, g->energy[i]);
            insert(peaks, i, g->crest[i]);
        }
    }
    return energies[28] < 2.51188643150958*energies[3] && peaks[15]+peaks[16] < 0.6;
}

static void recover(guard_t *g, int16_t *out) {
#ifdef ACOUSTIC_DRY_SKIP
    /* All restoration terms are zero for identical buffers. The energy
     * estimators still advance independently from their previous values. */
    if (!memcmp(out,g->previous,sizeof(g->previous))) {
#ifdef ACOUSTIC_RESERVE
        double power=0.;
        for (int i=0; i<HOP; ++i) power+=(double)out[i]*out[i];
        g->dry_power+=(power-g->dry_power)/32.;
        g->wet_power+=(power-g->wet_power)/32.;
#endif
        return;
    }
#endif
#ifdef ACOUSTIC_DETAIL
    /* Sliding DC estimate with edge extension. No future hop required. */
    enum { RADIUS=6 };
    int history[RADIUS], first=g->previous[0]-out[0];
    int low=(RADIUS+1)*first;
    for (int i=0; i<RADIUS; ++i) {
        history[i]=first;
        low+=g->previous[i+1]-out[i+1];
    }
    /* Suppress detail recovery on broadband noise. Use the same hop as
     * the restored samples, including when the next hop is silent. */
    double power=1., difference=0.;
    for (int i=0; i<HOP; ++i) {
        double x=g->previous[i];
        power+=x*x;
        if (i) {
            double d=x-g->previous[i-1];
            difference+=d*d;
        }
    }
    double budget=0.;
    double detail=g->novel*0.65*fmin(1.,fmax(0.,1.5-2.*difference/power));
#endif
    /* Preserve the original left difference before overwriting this hop. */
    int left = g->previous[0]-out[0];
#ifdef ACOUSTIC_RESERVE
    double mix=1./3.+fmin(1.,fmax(0.,(.4-g->wet_power/(g->dry_power+1.))*6.))/6.;
    double dry=0., wet=0.;
#endif
#ifdef ACOUSTIC_SPATIAL
    int last_sum = 0;
#endif
    for (int i = 0; i < HOP; ++i) {
        int center = g->previous[i]-out[i];
        int right = i+1 < HOP ? g->previous[i+1]-out[i+1] : center;
#ifdef ACOUSTIC_SPATIAL
        int sum = left+2*center+right;
        int next = i+2 < HOP ? g->previous[i+2]-out[i+2] : right;
        int next_sum = i+1 < HOP ? center+2*right+next : sum;
        if (!i) last_sum = sum;
        double delta = sum/4.0+g->spatial[0]*(last_sum-2*sum+next_sum)/16.0;
#ifdef ACOUSTIC_RESERVE
        long sample = lrint(out[i]+delta*mix);
#else
        long sample = lrint(out[i]+delta/3.0);
#endif
        last_sum = sum;
#else
#ifdef ACOUSTIC_RESERVE
        long sample = lrint(out[i]+(left+2*center+right)*mix*.25);
#else
        long sample = lrint(out[i]+(left+2*center+right)/12.0);
#endif
#endif
#ifdef ACOUSTIC_DETAIL
        long original=sample>INT16_MAX ? INT16_MAX : sample<INT16_MIN ? INT16_MIN : sample;
        budget+=(double)original*original;
        sample+=lrint(detail*(center-low/(2.*RADIUS+1.)));
        int next_index=i+RADIUS+1<HOP ? i+RADIUS+1 : HOP-1;
        low+=g->previous[next_index]-out[next_index]-history[i%RADIUS];
        history[i%RADIUS]=center;
#endif
        out[i] = (int16_t)(sample > INT16_MAX ? INT16_MAX :
                           sample < INT16_MIN ? INT16_MIN : sample);
        left = center;
#ifdef ACOUSTIC_RESERVE
        dry+=(double)g->previous[i]*g->previous[i];
        wet+=(double)out[i]*out[i];
#endif
    }
#ifdef ACOUSTIC_RESERVE
#ifdef ACOUSTIC_DETAIL
    /* Keep the original reserve estimator and never exceed the original
     * hop energy. Truncate toward zero to respect the bound. */
    if (wet>budget) {
        double scale=sqrt(budget/wet);
        for (int i=0; i<HOP; ++i) out[i]=(int16_t)(out[i]*scale);
    }
    wet=budget;
#endif
    g->dry_power+=(dry-g->dry_power)/32.;
    g->wet_power+=(wet-g->wet_power)/32.;
#endif
}

static void process(guard_t *g, const int16_t *y, const int16_t *ref, int16_t *out) {
    int restore = transient(g, y);
    int short_flags = short_trigger(g, y);
#ifdef ACOUSTIC_TEMPORAL_PRIOR
    if (g->recover_prior) short_flags |= RESTORE_BUFFER_ONLY;
#endif
    restore |= short_flags & RESET_NOISE_HISTORY;
    memcpy(out, restore ? g->previous : g->buffered, sizeof(g->previous));
    /* A newer weak trigger always dominates an older, fading window. */
    for (int i = 0; i < HOP; ++i) {
        int16_t dry = g->previous[i];
        if (g->protection >= 4) out[i] = dry;
        else if (g->protection) {
            unsigned offset = (3-g->protection)*HOP+i;
            double weight = 1.0-offset/(3.0*HOP-1);
            out[i] = (int16_t)lrint(weight*dry+(1-weight)*out[i]);
        }
    }
#ifdef ACOUSTIC_PEAK_PAIR
    if (short_flags & RESTORE_BUFFER_ONLY)
        memcpy(out, g->previous, sizeof(g->previous));
#endif
    recover(g,out);
    if (g->protection) --g->protection;
    int keep = 0;
#ifdef ACOUSTIC_KEEP_NOISE
    /* Preserve a full noise estimate only on live input with silent render.
     * Never train the estimate on a recovery hop. */
    if (restore && g->count == HISTORY && g->previous_score < -1.0) {
        for (int i=0; i<HOP; ++i) {
            if (ref[i]) { keep=0; break; }
            keep |= y[i]!=0;
        }
    }
#endif
    if (restore && !keep) {
        g->count = 0;
        g->gain = 1;
    }
    float target = !restore && steady(g, y, ref) ? g->gain+0.2f*(0.2f-g->gain) : 1.f;
    if (keep) target = g->gain;
#ifdef ACOUSTIC_DRY_SKIP
    if (g->gain==1.f && target==1.f)
        memcpy(g->buffered,y,sizeof(g->buffered));
    else
#endif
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
#ifdef ACOUSTIC_SPATIAL
    g->spatial[0] = g->spatial[1];
    g->spatial[1] = spatial_weight(left, right);
#else
    (void)left;
    (void)right;
#endif
}

_Static_assert((int)ACOUSTIC_HOP == (int)HOP, "hop mismatch");

acoustic_guard *acoustic_create(void) {
    guard_t *g = malloc(sizeof(*g));
    if (g) init(g);
    return g;
}

void acoustic_destroy(acoustic_guard *g) { free(g); }
size_t acoustic_state_bytes(void) { return sizeof(guard_t); }
int acoustic_spatial_enabled(void) { return CHANNELS == 4; }

int acoustic_reset(acoustic_guard *g) {
    if (!g) return -1;
    init(g);
    return 0;
}

static int overlaps(const int16_t *input, int16_t *output) {
    uintptr_t a = (uintptr_t)input, b = (uintptr_t)output;
    return (a > b ? a-b : b-a) < HOP*sizeof(*output);
}

int acoustic_process(acoustic_guard *g, const int16_t *mono, const int16_t *render,
                const int16_t *left, const int16_t *right, int16_t *output,
                size_t samples) {
    if (!g || !mono || !render || !output || samples != HOP ||
        overlaps(mono, output) || overlaps(render, output)) return -1;
    if (acoustic_spatial_enabled()) {
        if (!left || !right || overlaps(left, output) || overlaps(right, output)) return -1;
    } else if (left || right) return -1;
    run_hop(g, mono, render, left, right, output);
    return 0;
}

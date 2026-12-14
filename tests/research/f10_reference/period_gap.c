/* Private FE-F10-107 probe, 160-sample frames, known reference erasures. */
#include "aec/ap_aec.h"
#include <math.h>

static double similarity(const float *a, const float *b) {
    double ab = 0, aa = 0, bb = 0;
    for (int i = 0; i < 80; ++i) {
        ab += (double)a[i]*b[i];
        aa += (double)a[i]*a[i];
        bb += (double)b[i]*b[i];
    }
    return ab > 0 ? ab / sqrt(aa*bb) : 0;
}

static void restore_period(ap_aec_state_t *s, const float *ref) {
    const unsigned lost = s->missing;
    if (!lost || lost > s->active_taps || s->active_taps-lost < 160) return;
    const float *end = s->history + (s->pos + AP_AEC_CAP - lost);
    unsigned period = 0;
    double best = 0;
    for (unsigned lag = 80; lag <= s->active_taps-lost-80; ++lag) {
        double score = similarity(end-80, end-80-lag);
        if (score > best) {
            period = lag;
            best = score;
        }
    }
    if (!period) return;
    float predicted[80];
    const float *cycle = end-period;
    for (unsigned i = 0; i < 80; ++i) predicted[i] = cycle[(lost+i)%period];
    float gain = (float)(best*similarity(ref, predicted));
    if (!(gain > 0)) return;
    for (unsigned i = 0; i < lost; ++i) {
        unsigned j = (s->pos + AP_AEC_CAP - lost + i) % AP_AEC_CAP;
        s->history[j] = s->history[j+AP_AEC_CAP] = gain*cycle[i%period];
    }
}

static void period_process(ap_aec_state_t *s, int enabled, float mu, uint32_t samples,
                           const float *mic, const float *ref, float *out, float *echo,
                           int valid, int dt, ap_aec_result_t *result) {
    if (valid && enabled && samples == 160) restore_period(s, ref);
    ap_aec_backend_process(s, enabled, mu, samples, mic, ref, out, echo, valid, dt, result);
}

#define ap_aec_backend_process period_process
#include "repeat_gap.c"

/* Single-stream CLI scratch only. Do not link into the runtime. */
#include <string.h>
static struct {
    ap_aec_state_t other;
    float output[160], echo[160];
} scratch;

static double power(const float *x) {
    double sum = 0;
    for (int i = 0; i < 160; ++i) sum += (double)x[i]*x[i];
    return sum;
}

static void select_process(ap_aec_state_t *s, int enabled, float mu, uint32_t samples,
                           const float *mic, const float *ref, float *out, float *echo,
                           int valid, int dt, ap_aec_result_t *result) {
    const int compare = enabled && valid && samples == 160 && s->missing &&
                        s->missing <= s->active_taps && s->active_taps-s->missing >= 160;
    ap_aec_result_t other_result;
    if (compare) {
        scratch.other = *s;
        restore_period(&scratch.other, ref);
        ap_aec_backend_process(&scratch.other, enabled, mu, samples, mic, ref,
                               scratch.output, scratch.echo, valid, dt, &other_result);
    }
    ap_aec_backend_process(s, enabled, mu, samples, mic, ref, out, echo, valid, dt, result);
    if (compare && power(scratch.output) < power(out)) {
        *s = scratch.other;
        *result = other_result;
        memcpy(out, scratch.output, sizeof(scratch.output));
        memcpy(echo, scratch.echo, sizeof(scratch.echo));
    }
}

#define ap_aec_backend_process select_process
#include "repeat_gap.c"

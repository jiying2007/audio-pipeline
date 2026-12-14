/* FE-F10-16: host only, one stream per invocation. */
#include "enhance/ap_enhance.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static float previous[160], current[160];
static ap_vad_state_t shadow;
static int ready, initialized;

void __real_ap_ns_process(ap_ns_state_t *, ap_enhance_mode_t, float, const float *,
                          const float *, float *, uint32_t, int, int, int, ap_ns_result_t *);
void __real_ap_vad_process(ap_vad_state_t *, const float *, uint32_t, float, int, ap_vad_result_t *);

void __wrap_ap_ns_process(ap_ns_state_t *state, ap_enhance_mode_t mode, float floor,
                          const float *input, const float *echo, float *output,
                          uint32_t n, int res, int far, int dt, ap_ns_result_t *result) {
    if (n != 160 || ready || far || dt) exit(11);
    memcpy(current, input, sizeof(current));
    ready = 1;
    __real_ap_ns_process(state, mode, floor, input, echo, output, n, res, far, dt, result);
}

static void observe(ap_vad_state_t *s, const float *x, float upstream, ap_vad_result_t *result) {
    float e = 1e-12f, peak = 0.0f;
    for (int i = 0; i < 160; ++i) {
        e += x[i]*x[i];
        if (fabsf(x[i]) > peak) peak = fabsf(x[i]);
    }
    const double before[] = {sqrtf(e/160), peak, s->noise_rms, upstream, s->hangover};
    __real_ap_vad_process(s, x, 160, upstream, 1, result);
    const double after[] = {result->probability, result->active, s->noise_rms, s->hangover};
    if (fwrite(before, sizeof(before), 1, stderr) != 1 ||
        fwrite(after, sizeof(after), 1, stderr) != 1) exit(12);
}

void __wrap_ap_vad_process(ap_vad_state_t *state, const float *x, uint32_t n, float upstream,
                           int use_upstream, ap_vad_result_t *result) {
    if (!ready || n != 160 || !use_upstream) exit(13);
    if (!initialized) {
        ap_vad_init(&shadow);
        initialized = 1;
    }
    ap_vad_result_t other;
    observe(state, x, upstream, result);
    observe(&shadow, previous, upstream, &other);
    memcpy(previous, current, sizeof(previous));
    ready = 0;
}

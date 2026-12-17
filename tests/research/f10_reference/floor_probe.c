/* One synthetic stream per process. Only scalar diagnostics go to stderr. */
#include "enhance/ap_enhance.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

typedef void processor(ap_vad_state_t *, const float *, uint32_t, float, int, ap_vad_result_t *);
extern processor __real_ap_vad_process, floor_base_process, floor_slow_process,
                 floor_fast_process, floor_hold_process;
const unsigned char f10_state_size[sizeof(ap_vad_state_t)] = {0};

void __wrap_ap_vad_process(ap_vad_state_t *s, const float *x, uint32_t n, float p, int use,
                           ap_vad_result_t *r) {
    static ap_vad_state_t states[4];
    static int initialized;
    static processor *const process[] = {floor_base_process, floor_slow_process,
                                         floor_fast_process, floor_hold_process};
    if (!use || n != 160) exit(20);
    if (!initialized) {
        for (int j = 0; j < 4; ++j) ap_vad_init(&states[j]);
        initialized = 1;
    }
    float energy = 1e-12f, peak = 0;
    for (uint32_t i = 0; i < n; ++i) {
        energy += x[i]*x[i];
        if (fabsf(x[i]) > peak) peak = fabsf(x[i]);
    }
    const float rms = sqrtf(energy/n);
    const float crest = 20.0f*log10f((peak+1e-7f)/(rms+1e-7f));
    __real_ap_vad_process(s, x, n, p, use, r);
    for (int j = 0; j < 4; ++j) {
        ap_vad_result_t v;
        const float before = states[j].noise_rms;
        const unsigned hold = states[j].hangover;
        process[j](&states[j], x, n, p, use, &v);
        if (!j && (s->noise_rms != states[j].noise_rms || s->hangover != states[j].hangover ||
                   r->active != v.active || r->probability != v.probability)) exit(21);
        const double row[] = {before, hold, v.probability, v.active, states[j].noise_rms, crest};
        if (fwrite(row, sizeof(row), 1, stderr) != 1) exit(22);
    }
}

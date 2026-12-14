/* FE-F10-29: one observer per fixed host process, no coefficient export. */
#include "aec/ap_aec.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#if defined(AP_BUILD_AEC_MDF)
#define FILTER(s) ((s)->backend.weights)
#else
#define FILTER(s) ((s)->weights)
#endif

extern void __real_ap_aec_backend_process(ap_aec_state_t *, int, float, uint32_t,
    const float *, const float *, float *, float *, int, int, ap_aec_result_t *);

void __wrap_ap_aec_backend_process(ap_aec_state_t *s, int enabled, float mu, uint32_t n,
    const float *mic, const float *ref, float *out, float *echo, int far, int dt,
    ap_aec_result_t *result) {
    static unsigned char before[sizeof(FILTER(s))];
    if (!enabled || n != 160) exit(10);
    memcpy(before, FILTER(s), sizeof(before));
    __real_ap_aec_backend_process(s, enabled, mu, n, mic, ref, out, echo, far, dt, result);
    const int changed = memcmp(before, FILTER(s), sizeof(before)) != 0;
    const float row[] = {(float)far, (float)dt, (float)changed};
    if (fwrite(row, sizeof(row), 1, stderr) != 1) exit(11);
}

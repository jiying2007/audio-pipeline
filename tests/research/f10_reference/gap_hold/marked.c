/* One offline stream per process. Read one explicit flag after each PCM pair. */
#include "aec/ap_aec.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#if defined(AP_BUILD_AEC_MDF)
#define WEIGHTS(s) ((s)->backend.weights)
#else
#define WEIGHTS(s) ((s)->weights)
#endif

int f10_missing;
void __real_ap_aec_backend_process(ap_aec_state_t *, int, float, uint32_t,
                                    const float *, const float *, float *, float *,
                                    int, int, ap_aec_result_t *);
void __wrap_ap_aec_backend_process(ap_aec_state_t *s, int enabled, float mu, uint32_t n,
                                    const float *mic, const float *ref, float *out,
                                    float *echo, int far, int dt, ap_aec_result_t *r) {
    static unsigned char saved[sizeof(WEIGHTS(s))];
    f10_missing = fgetc(stdin);
    if (f10_missing != 0 && f10_missing != 1) exit(11);
    if (f10_missing) {
        for (uint32_t i = 0; i < n; ++i) if (ref[i] != 0.f) exit(12);
        memcpy(saved, WEIGHTS(s), sizeof(saved));
    }
    __real_ap_aec_backend_process(s, enabled, mu, n, mic, ref, out, echo, far, dt, r);
    if (f10_missing && memcmp(saved, WEIGHTS(s), sizeof(saved))) exit(13);
}

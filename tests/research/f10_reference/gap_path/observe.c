/* Read mono at the backend boundary before the pipeline reuses its storage. */
#include "aec/ap_aec.h"
#include <stdio.h>
#include <stdlib.h>

void __real_ap_aec_backend_process(ap_aec_state_t *, int, float, uint32_t,
                                    const float *, const float *, float *, float *,
                                    int, int, ap_aec_result_t *);

void __wrap_ap_aec_backend_process(ap_aec_state_t *s, int enabled, float mu, uint32_t n,
                                    const float *mic, const float *ref, float *out,
                                    float *echo, int far, int dt, ap_aec_result_t *r) {
    if (n != 160 || !enabled || !echo) exit(11);
    if (fwrite(mic, sizeof(*mic), n, stderr) != n ||
        fwrite(ref, sizeof(*ref), n, stderr) != n) exit(12);
    __real_ap_aec_backend_process(s, enabled, mu, n, mic, ref, out, echo, far, dt, r);
    const float flags[2] = {(float)far, (float)dt};
    if (fwrite(echo, sizeof(*echo), n, stderr) != n ||
        fwrite(out, sizeof(*out), n, stderr) != n ||
        fwrite(flags, sizeof(float), 2, stderr) != 2) exit(13);
}

#include "aec/ap_aec.h"
#ifdef F10_SIZE
ap_aec_state_t instance_size;
#else
#include <string.h>

_Static_assert(AP_AEC_CAP >= 768, "requires 48 ms at 16 kHz");
static ap_aec_state_t a, b, saved, fresh;

static void feed(ap_aec_state_t *s, int lost) {
    float mic[160], ref[160], out[160], echo[160];
    ap_aec_result_t result;
    for (int i = 0; i < 160; ++i) {
        mic[i] = (i % 5) * .01f;
        ref[i] = lost ? 0.f : (i % 7) * .02f;
    }
    ap_aec_backend_process(s, 1, .22f, 160, mic, ref, out, echo, !lost, 0, &result);
}

int main(void) {
    ap_aec_backend_init(&fresh, 160, 768, 1);
    for (int n = 1; n <= 6; ++n) {
        a = b = fresh;
        feed(&a, 0);
        feed(&b, 0);
        for (int i = 0; i < n; ++i) {
            feed(&a, 1);
            feed(&b, 1);
        }
        if (a.missing != (n < 5 ? 160u*n : 768u) || !(a.full_power > 0.f)) return 1;
        saved = b;
        ap_aec_backend_reset(&a);
        if (memcmp(&a, &fresh, sizeof(a)) || memcmp(&b, &saved, sizeof(b))) return 2;
        feed(&a, 1);
        feed(&b, 1);
        feed(&saved, 1);
        if (memcmp(&b, &saved, sizeof(b))) return 3;
        ap_aec_backend_init(&b, 160, 768, 1);
        if (memcmp(&b, &fresh, sizeof(b))) return 4;
    }
    return 0;
}
#endif

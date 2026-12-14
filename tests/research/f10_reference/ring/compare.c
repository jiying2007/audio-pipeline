/* Emit synthetic sync observations only. Compare complete bytes, not hashes alone. */
#include "sync/ap_sync.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void emit(const void *data, size_t n) {
    if (fwrite(data, 1, n, stdout) != n) exit(2);
}

static void observe(ap_sync_state_t *s, unsigned n) {
    float out[160];
    int rc = ap_sync_get_reference(s, n, out);
    emit(&rc, sizeof(rc));
    emit(out, n*sizeof(float));
    ap_sync_status_t status = {0};
    ap_sync_get_status(s, &status);
    emit(&status, sizeof(status));
}

int main(void) {
    uint32_t seed = 58;
    for (unsigned rate = 8000; rate <= 16000; rate *= 2) {
        const unsigned n = rate/100, max = rate*3/10;
        float block[160];
        ap_sync_state_t s;
        ap_sync_init(&s, max);
        observe(&s, n);
        for (unsigned f = 0; f < 1200; ++f) {
            if (f == 600) ap_sync_reset(&s);
            for (unsigned i = 0; i < n; ++i) {
                seed = seed*1664525u + 1013904223u;
                block[i] = (float)(1 + (seed >> 8))/16777216.f;
            }
            unsigned pushes = f%13 == 0 ? 0 : f%7 == 0 ? 3 : 1;
            for (unsigned j = 0; j < pushes; ++j)
                ap_sync_push_render(&s, block, n, f);
            ap_sync_event_t event;
            memset(&event, 0, sizeof(event));
            ap_sync_track_delay(&s, block, n, rate, 300, 1, 1, &event);
            emit(&event, sizeof(event));
            int gap = ap_sync_note_capture(&s, f);
            emit(&gap, sizeof(gap));
            if (f%23 == 0) {
                memset(&event, 0, sizeof(event));
                uint64_t ts = 1000000000ull+10000000ull*f;
                int ok = ap_sync_observe_timestamps(&s, ts+(f%2 ? 300000000 : 301000000),
                                                    ts, rate, 300, &event);
                emit(&ok, sizeof(ok));
                emit(&event, sizeof(event));
            }
            observe(&s, n);
        }
        for (unsigned delay = 0; delay <= max; ++delay) {
            s.delay_samples = delay;
            for (int sign = -1; sign <= 1; ++sign) {
                s.drift_credit = sign*0.75f;
                observe(&s, n);
            }
        }
    }
    return fflush(stdout) != 0;
}

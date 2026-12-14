/* Compile with the generated FE-F10-187 directory on the include path. */
#define main gap_probe_main
#include <cycle.c>
#undef main

static ap_aec_state_t control;

int main(void) {
    for (int adapt = 0; adapt <= 1; ++adapt) {
        ap_aec_backend_init(&state, 160, 768, 1);
        for (int i = 0; i < 768; ++i) state.weights[i] = (float)(i+1)/1024.f;
        control = state;
        correction_t c = {{0}, 768};
        c.sample[767] = 1.f;
        int changed = 0;
        for (int frame = 0; frame < 6; ++frame) {
            float mic[160], ref[160], x[160], y[160], a[160], b[160];
            ap_aec_result_t r, t;
            for (int i = 0; i < 160; ++i) {
                mic[i] = adapt ? (i%19-9)/32.f : 0.f;
                ref[i] = adapt ? (i%17-8)/32.f : 0.f;
            }
            const float mu = adapt ? .22f : 0.f;
            ap_aec_backend_process(&control, 1, mu, 160, mic, ref, x, a, 1, 0, &r);
            correct_output(&c, &state, 1, mu, 160, mic, ref, y, b, 1, 0, &t);
            if (memcmp(&state, &control, sizeof(state))) return 1;
            for (int i = 0; i < 160; ++i) {
                const int index = 767-(frame*160+i);
                if (!adapt) {
                    const float target = index > 0 ? index/1024.f : 0.f;
                    if (y[i] != -target || b[i] != target) return 2;
                }
                if (index <= 0 && (x[i] != y[i] || a[i] != b[i])) return 3;
                if (x[i] != y[i]) changed = 1;
            }
            advance_correction(&c);
        }
        if (!changed || c.live) return 4;
    }
    return 0;
}

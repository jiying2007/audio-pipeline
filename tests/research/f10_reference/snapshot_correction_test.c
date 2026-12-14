/* Compile with the generated FE-F10-227 directory on the include path. */
#define main gap_probe_main
#include <cycle.c>
#undef main

static ap_aec_state_t control;

int main(void) {
    if (projected_gain(1, 0) != 0 || projected_gain(-1, 1) != 0 ||
        projected_gain(1, 2) != .5f || projected_gain(2, 1) != 1) return 5;
    for (int adapt = 0; adapt <= 1; ++adapt) {
        ap_aec_backend_init(&state, 160, 768, 1);
        for (int i = 0; i < 768; ++i) state.weights[i] = (float)(i+1)/1024.f;
        control = state;
        correction_t c = {0};
        state.missing = 160;
        float ones[160];
        for (int i = 0; i < 160; ++i) ones[i] = 1;
        for (int i = 0; i < 2*AP_AEC_CAP; ++i) state.history[i] = 1;
        state.taps = 0;
        if (restore_period(&state, ones, 80, &c)) return 12;
        state.taps = 768;
        if (!restore_period(&state, ones, 80, &c) || c.live != 768 ||
            memcmp(c.snapshot, control.weights, sizeof(c.snapshot))) return 13;
        state = control;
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
            if (memcmp(c.snapshot, control.weights, sizeof(c.snapshot)) && !adapt) return 14;
            for (int j = 0; j < 768; ++j)
                if (c.snapshot[j] != (float)(j+1)/1024.f) return 15;
            double before = 0, after = 0;
            float energy = 1.e-12f;
            for (int i = 0; i < 160; ++i) {
                before += (double)x[i]*x[i];
                after += (double)y[i]*y[i];
                energy += b[i]*b[i];
                const int index = 767-(frame*160+i);
                if (!adapt && (y[i] != 0 || b[i] != 0)) return 2;
                if (index <= 0 && (x[i] != y[i] || a[i] != b[i])) return 3;
                if (x[i] != y[i]) changed = 1;
            }
            if (after > before*(1.+1.e-6) || energy/160.f != t.echo_energy) return 6;
            advance_correction(&c);
        }
        if ((adapt && !changed) || c.live) return 4;
    }
    return 0;
}

/* Compile with the generated FE-F10-237 directory on the include path. */
#define main gap_probe_main
#include <cycle.c>
#undef main

static ap_aec_state_t control;

int main(void) {
    if (projected_gain(1, 0) != 0 || projected_gain(-1, 1) != 0 ||
        projected_gain(1, 2) != .5f || projected_gain(2, 1) != 1) return 5;
    float cycle[81], render[160], zeros[160] = {0};
    for (int j = 0; j < 81; ++j) cycle[j] = (float)(j-40);
    for (int j = 0; j < 160; ++j) render[j] = cycle[(320+j)%81];
    if (agreement(zeros, 80, 160, zeros) != 0 ||
        agreement(cycle, 81, 320, render) != 1) return 20;
    for (int j = 0; j < 160; ++j) render[j] *= 2;
    if (agreement(cycle, 81, 320, render) != .8f) return 21;
    for (int j = 0; j < 160; ++j) render[j] *= -1;
    if (agreement(cycle, 81, 320, render) != 0) return 22;
    for (int adapt = 0; adapt <= 1; ++adapt) {
        ap_aec_backend_init(&state, 160, 768, 1);
        for (int i = 0; i < 768; ++i) state.weights[i] = (float)(i+1)/1024.f;
        control = state;
        correction_t c = {0};
        unsigned received = 0;
        for (unsigned j = 0; j < 200; ++j) {
            state.weights[0] = (float)(j+1);
            prepare_reference(&state, &received, &c, zeros, 0);
            const unsigned expected = j < 16 ? 0 : (j/16-1)*16+1;
            if (c.snapshot[c.next][0] != (float)expected) return 24;
            if (j == 197 && expected != 177) return 25;
        }
        correction_t saved = c;
        prepare_reference(&state, &received, &c, zeros, 1);
        if (memcmp(&saved, &c, sizeof(c))) return 26;
        state.missing = 160;
        prepare_reference(&state, &received, &c, zeros, 0);
        if (c.phase != saved.phase || c.next != saved.next) return 27;
        state.missing = 0;
        c.live = 768;
        for (unsigned j = 0; j < 5; ++j) {
            prepare_reference(&state, &received, &c, zeros, 0);
            if (c.phase != saved.phase || c.next != saved.next) return 28;
            advance_correction(&c);
        }
        prepare_reference(&state, &received, &c, zeros, 0);
        if (c.phase != saved.phase+1) return 29;
        c = (correction_t){0};
        state = control;
        received = 0;
        for (int j = 0; j <= 16; ++j)
            prepare_reference(&state, &received, &c, zeros, 0);
        state.weights[0] = 4.f;
        state.missing = 160;
        float ones[160];
        for (int i = 0; i < 160; ++i) ones[i] = 1;
        for (int i = 0; i < 2*AP_AEC_CAP; ++i) state.history[i] = 1;
        state.taps = 0;
        if (restore_period(&state, ones, 80, &c)) return 12;
        state.taps = 768;
        if (!restore_period(&state, ones, 80, &c) || c.live != 768 ||
            memcmp(c.snapshot[c.next], control.weights, sizeof(c.snapshot[c.next]))) return 13;
        if (c.confidence != 1.f) return 23;
        state = control;
        c.sample[767] = 1.f;
        int changed = 0;
        for (int frame = 0; frame < 6; ++frame) {
            float mic[160], ref[160], x[160], y[160], a[160], b[160];
            ap_aec_result_t r, t;
            for (int i = 0; i < 160; ++i) {
                mic[i] = adapt ? (i%19-9)/32.f : 0.f;
                ref[i] = (i%17-8)/32.f;
            }
            const float mu = adapt ? .22f : 0.f;
            ap_aec_backend_process(&control, 1, mu, 160, mic, ref, x, a, 1, 0, &r);
            correct_output(&c, &state, 1, mu, 160, mic, ref, y, b, 1, 0, &t);
            if (memcmp(&state, &control, sizeof(state))) return 1;
            if (memcmp(c.snapshot[c.next], control.weights, sizeof(c.snapshot[c.next])) && !adapt) return 14;
            for (int j = 0; j < 768; ++j)
                if (c.snapshot[c.next][j] != (float)(j+1)/1024.f) return 15;
            float energy = 1.e-12f;
            for (int i = 0; i < 160; ++i) {
                energy += b[i]*b[i];
                const int index = 767-(frame*160+i);
                const float expected = index > 0 ? index/1024.f : 0.f;
                if (y[i] != x[i]-expected || b[i] != a[i]+expected) return 2;
                if (index <= 0 && (x[i] != y[i] || a[i] != b[i])) return 3;
                if (x[i] != y[i]) changed = 1;
            }
            if (energy/160.f != t.echo_energy) return 6;
            advance_correction(&c);
        }
        if ((adapt && !changed) || c.live) return 4;
    }
    return 0;
}

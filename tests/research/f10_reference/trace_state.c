/* Host-only GAP-06 observer. Count calls independently of coefficient motion. */
#include "aec/ap_aec.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

unsigned f10_updates;
static ap_aec_state_t previous;

static void accumulate(double value, double old, double *norm, double *delta) {
    *norm += value*value;
    *delta += (value-old)*(value-old);
}

void f10_note(const ap_aec_state_t *state, float echo_power) {
    double norm = 0, delta = 0, history = 0;
#if defined(AP_BUILD_AEC_MDF)
    const ap_mdf_state_t *s = &state->backend;
    history = s->x_power_total;
    for (uint32_t part = 0; part < s->active_partitions; ++part) {
        for (uint32_t k = 0; k < s->bins; ++k) {
            ap_complex_t w = s->weights[part][k];
            ap_complex_t old = previous.backend.weights[part][k];
            accumulate(w.re, old.re, &norm, &delta);
            accumulate(w.im, old.im, &norm, &delta);
        }
    }
#else
    for (uint32_t k = 0; k < state->active_taps; ++k) {
        accumulate(state->weights[k], previous.weights[k], &norm, &delta);
        const double sample = state->history[state->pos + AP_AEC_CAP - state->active_taps + k];
        history += sample*sample;
    }
#endif
    const double values[] = {sqrt(norm), sqrt(delta), history, f10_updates, echo_power};
    if (fwrite(values, sizeof(values), 1, stderr) != 1) exit(9);
    previous = *state;
    f10_updates = 0;
}

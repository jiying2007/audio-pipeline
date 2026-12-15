#include "acoustic_stream.h"
#include "acoustic_spectrum.h"
#include <stdlib.h>

_Static_assert((int)ACOUSTIC_HOP == (int)SPECTRUM_HOP, "incompatible hops");
_Static_assert((int)ACOUSTIC_RATE == (int)SPECTRUM_RATE, "incompatible rates");

struct acoustic_stream {
    acoustic_guard *guard;
    acoustic_spectrum *spectrum;
    double dry[2*ACOUSTIC_HOP];
    int16_t mono[ACOUSTIC_HOP];
};

size_t acoustic_stream_bytes(void) {
    return sizeof(acoustic_stream)+acoustic_state_bytes()+spectrum_state_bytes();
}

void acoustic_stream_destroy(acoustic_stream *s) {
    if (!s) return;
    acoustic_destroy(s->guard);
    spectrum_destroy(s->spectrum);
    free(s);
}

acoustic_stream *acoustic_stream_create(void) {
    acoustic_stream *s = malloc(sizeof(*s));
    if (!s) return NULL;
    s->guard = acoustic_create();
    s->spectrum = spectrum_create();
    if (!s->guard || !s->spectrum) {
        acoustic_stream_destroy(s);
        return NULL;
    }
    return s;
}

int acoustic_stream_reset(acoustic_stream *s) {
    if (!s) return -1;
    spectrum_reset(s->spectrum);
    return acoustic_reset(s->guard);
}

static int aliases(const void *p, size_t bytes, const int16_t *out) {
    uintptr_t a = (uintptr_t)p, b = (uintptr_t)out;
    return a <= b ? b-a < bytes : a-b < ACOUSTIC_HOP*sizeof(*out);
}

int acoustic_stream_process(acoustic_stream *s, const int16_t *left,
    const int16_t *right, const int16_t *render, const double *residual,
    size_t frames, int16_t *out) {
    static const int16_t silent[ACOUSTIC_HOP] = {0};
    if (!s || !left || !right || !out || frames != ACOUSTIC_HOP ||
        (!render != !residual) || aliases(left, sizeof(silent), out) ||
        aliases(right, sizeof(silent), out) ||
        (render && aliases(render, sizeof(silent), out)) ||
        (residual && aliases(residual, sizeof(s->dry), out))) return -1;
    if (!residual) {
        for (size_t i = 0; i < frames; ++i) {
            s->dry[2*i] = left[i];
            s->dry[2*i+1] = right[i];
        }
        residual = s->dry;
        render = silent;
    }
    if (spectrum_process(s->spectrum, residual, frames, s->mono)) return -1;
    int spatial = acoustic_spatial_enabled();
    return acoustic_process(s->guard, s->mono, render,
                            spatial ? left : NULL, spatial ? right : NULL, out, frames);
}

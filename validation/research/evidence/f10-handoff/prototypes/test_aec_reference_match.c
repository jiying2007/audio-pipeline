#include "aec_reference_match.h"

#include <assert.h>
#include <stdio.h>

static int16_t x[F10_REF_CALIBRATION_SAMPLES], y[F10_REF_CALIBRATION_SAMPLES];

static void observe(struct f10_reference_calibration *s, uint64_t te, uint64_t ti,
                    uint64_t re, uint64_t ri, int expected, float target)
{
    struct f10_reference_window trusted = {x, te, ti};
    struct f10_reference_window measured = {y, re, ri};
    float gain = -17.0f;
    assert(f10_reference_observe(s, trusted, measured, &gain) == expected);
    if (expected) assert(gain > target * 0.999f && gain < target * 1.001f);
    else assert(gain == -17.0f);
}

int main(void)
{
    unsigned rng = 5;
    for (unsigned i = 0; i < F10_REF_CALIBRATION_SAMPLES; i++) {
        rng = rng * 1664525u + 1013904223u;
        x[i] = (int16_t)(16 * ((int)((rng >> 20) & 2047u) - 1024));
        y[i] = x[i] / 4;
    }
    struct f10_reference_calibration s = {0};
    observe(&s, 1, 0, 1, 0, 0, 4);
    observe(&s, 1, 3200, 1, 3200, 0, 4);
    observe(&s, 1, 6400, 1, 6400, 1, 4);
    observe(&s, 1, 9600, 1, 9601, 0, 4);
    observe(&s, 1, 12800, 1, 12800, 0, 4);
    observe(&s, 1, 16000, 1, 16000, 0, 4);
    observe(&s, 1, 19200, 1, 19200, 1, 4);
    observe(&s, 2, 0, 2, 0, 0, 4);
    observe(&s, 2, 3200, 2, 3200, 0, 4);
    for (unsigned i = 0; i < F10_REF_CALIBRATION_SAMPLES; i++) y[i] = x[i] / 16;
    observe(&s, 2, 6400, 2, 6400, 0, 16);
    observe(&s, 2, 9600, 2, 9600, 0, 16);
    observe(&s, 2, 12800, 2, 12800, 1, 16);
    observe(&s, 2, 19200, 2, 19200, 0, 16);
    observe(&s, 2, UINT64_MAX - 3199, 2, UINT64_MAX - 3199, 0, 16);
    puts("reference calibration rejects unknown alignment, epoch changes, stream gaps and unstable levels");
    return 0;
}

#ifndef F10_AEC_REFERENCE_MATCH_H
#define F10_AEC_REFERENCE_MATCH_H

#include <stdint.h>

enum { F10_REF_CALIBRATION_SAMPLES = 3200 };

struct f10_reference_window {
    const int16_t *pcm;
    uint64_t epoch;
    uint64_t first_sample;
};

struct f10_reference_calibration {
    uint64_t epoch;
    uint64_t next_sample;
    float gain;
    unsigned accepted;
};

/* Initialize state to zero. Each input must be a copy of the same PCM16 render,
 * on a shared nonzero epoch. Buffers each contain 3200 samples at 16 kHz. */
/* Return 1 only after three consecutive consistent windows. Return 0 on uncertainty.
 * A return of 0 leaves gain untouched. No audio is modified. */
int f10_reference_observe(struct f10_reference_calibration *state,
                          struct f10_reference_window nominal,
                          struct f10_reference_window measured, float *gain);

#endif

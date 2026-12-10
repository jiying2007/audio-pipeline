#include "aec_reference_match.h"

#include <stddef.h>

enum { window = F10_REF_CALIBRATION_SAMPLES, centered_samples = window - 2 };

struct moments {
    int64_t sum;
    int64_t square;
    int64_t cross;
};

static double peak_score(const struct moments *observed, int64_t x_sum, double x_energy,
                         double *energy, double *cross)
{
    *cross = observed->cross - (double)x_sum * observed->sum / centered_samples;
    *energy = observed->square - (double)observed->sum * observed->sum / centered_samples;
    if (*energy < 8.0 * 8.0 * centered_samples || *cross <= 0.0) return 0.0;
    return *cross * *cross / (x_energy * *energy);
}

static float gain_for_window(const int16_t *nominal, const int16_t *measured)
{
    int64_t x_sum = 0, x_square = 0;
    struct moments shifted[3] = {{0}};
    for (unsigned i = 1; i < window - 1; i++) {
        const int x = nominal[i];
        if (x == INT16_MAX || x == INT16_MIN) return 0;
        x_sum += x;
        x_square += x * x;
        for (unsigned j = 0; j < 3; j++) {
            const int y = measured[i + j - 1];
            if (y == INT16_MAX || y == INT16_MIN) return 0;
            shifted[j].sum += y;
            shifted[j].square += y * y;
            shifted[j].cross += x * y;
        }
    }
    const double x_energy = x_square - (double)x_sum * x_sum / centered_samples;
    if (x_energy < 256.0 * 256.0 * centered_samples) return 0;
    double energy, cross, unused_energy, unused_cross;
    const double same = peak_score(shifted + 1, x_sum, x_energy, &energy, &cross);
    const double previous = peak_score(shifted, x_sum, x_energy, &unused_energy, &unused_cross);
    const double next = peak_score(shifted + 2, x_sum, x_energy, &unused_energy, &unused_cross);
    if (same < 0.990025 || same <= previous + 1.0e-7 || same <= next + 1.0e-7) return 0;
    const double ratio = cross / energy;
    return (ratio >= 0.98 && ratio <= 64.0) ? (float)ratio : 0.0f;
}

int f10_reference_observe(struct f10_reference_calibration *state,
                          struct f10_reference_window nominal,
                          struct f10_reference_window measured, float *gain)
{
    if (!nominal.pcm || !measured.pcm || !nominal.epoch || nominal.epoch != measured.epoch ||
        nominal.first_sample != measured.first_sample || nominal.first_sample > UINT64_MAX - window) {
        *state = (struct f10_reference_calibration){0};
        return 0;
    }
    if (state->epoch != nominal.epoch || state->next_sample != nominal.first_sample) state->accepted = 0;
    state->epoch = nominal.epoch;
    state->next_sample = nominal.first_sample + window;
    const float observed = gain_for_window(nominal.pcm, measured.pcm);
    if (observed == 0.0f) {
        state->accepted = 0;
        return 0;
    }
    if (!state->accepted || observed < state->gain * 0.98f || observed > state->gain * 1.02f) {
        state->gain = observed;
        state->accepted = 1;
        return 0;
    }
    if (state->accepted < 3) state->accepted++;
    state->gain += (observed - state->gain) / state->accepted;
    if (state->accepted < 3) return 0;
    *gain = state->gain;
    return 1;
}

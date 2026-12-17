/* Research-only conditional bound on two S16 residual components.
 * A synthetic certificate is a declared mathematical assumption, not a
 * physical echo-model qualification or a cryptographic attestation.
 * This module never modifies audio and is not linked into the SDK.
 */
#include <stddef.h>
#include <stdint.h>

#define LT7_FRAME_SAMPLES 160u
#define LT7_SYNTHETIC_FIXTURE_BOUND 1u

enum lt7_status {
    LT7_INVALID_INPUT = 0,
    LT7_NO_ADMITTED_BOUND = 1,
    LT7_STALE_OR_WRONG_EPOCH = 2,
    LT7_INDETERMINATE = 3,
    LT7_CONDITIONAL_NEAR_LOWER_BOUND = 4
};

struct lt7_certificate {
    uint32_t authority;
    uint32_t source_id;
    uint64_t epoch;
    uint64_t issued_frame;
    uint64_t valid_from;
    uint64_t valid_through;
    uint32_t common_norm_upper;
    uint32_t differential_norm_upper;
};

struct lt7_result {
    uint32_t status;
    uint32_t reserved;
    uint64_t common_energy;
    uint64_t differential_energy;
    uint64_t common_lower_energy;
    uint64_t differential_lower_energy;
};

/* Fixed 32 iterations, no floating point, no division, no allocation. */
static uint32_t floor_sqrt_u64(uint64_t value)
{
    uint64_t root = 0u;
    uint64_t bit = UINT64_C(1) << 62;
    for (; bit != 0u; bit >>= 2) {
        if (value >= root + bit) {
            value -= root + bit;
            root = (root >> 1) + bit;
        } else {
            root >>= 1;
        }
    }
    return (uint32_t)root;
}

static uint64_t lower_energy(uint64_t energy, uint32_t nuisance_norm_upper)
{
    uint32_t norm_floor = floor_sqrt_u64(energy);
    uint64_t lower = norm_floor > nuisance_norm_upper
        ? (uint64_t)(norm_floor - nuisance_norm_upper) : 0u;
    return lower * lower;
}

int lt7_synthetic_bound(const int16_t *common, const int16_t *differential,
                        size_t samples, uint64_t epoch, uint64_t frame,
                        const struct lt7_certificate *certificate,
                        struct lt7_result *out)
{
    if (out == NULL) {
        return LT7_INVALID_INPUT;
    }
    *out = (struct lt7_result){0};
    if (common == NULL || differential == NULL || samples != LT7_FRAME_SAMPLES
        || epoch == 0u) {
        return LT7_INVALID_INPUT;
    }
    for (size_t i = 0u; i < LT7_FRAME_SAMPLES; ++i) {
        int64_t c = common[i];
        int64_t d = differential[i];
        out->common_energy += (uint64_t)(c * c);
        out->differential_energy += (uint64_t)(d * d);
    }
    /* This test-only authority value is not a security boundary. */
    if (certificate == NULL || certificate->authority != LT7_SYNTHETIC_FIXTURE_BOUND
        || certificate->source_id == 0u) {
        out->status = LT7_NO_ADMITTED_BOUND;
        return (int)out->status;
    }
    if (certificate->epoch != epoch || certificate->issued_frame >= frame
        || certificate->issued_frame >= certificate->valid_from
        || certificate->valid_from > certificate->valid_through
        || frame < certificate->valid_from || frame > certificate->valid_through) {
        out->status = LT7_STALE_OR_WRONG_EPOCH;
        return (int)out->status;
    }
    out->common_lower_energy = lower_energy(out->common_energy,
                                            certificate->common_norm_upper);
    out->differential_lower_energy = lower_energy(out->differential_energy,
                                                  certificate->differential_norm_upper);
    out->status = (out->common_lower_energy || out->differential_lower_energy)
        ? LT7_CONDITIONAL_NEAR_LOWER_BOUND : LT7_INDETERMINATE;
    return (int)out->status;
}

/* Research-only dual-reference NLMS near-end restoration after fixed AEC3.
 * No ground-truth inputs; no upstream AEC3 state changes. 16 kHz mono output.
 * Stateful, causal, no allocation, no lookahead, no S16 output normalization.
 */
#include <math.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>

#define RING 1024u
#define RENDER_TAPS 128u
#define RENDER_STRIDE 4u
#define BLOCK_TAPS 16u
#define TAPS (RENDER_TAPS + BLOCK_TAPS)
#define EPS 1.0e-6f
#define MU 0.25f
#define SMOOTH 0.99f

struct lt4_state {
    float r[RING], d[RING], l[RING], w[TAPS];
    float error_power, predict_power;
    uint64_t samples, active, changed, clips;
};

size_t lt4_state_bytes(void) { return sizeof(struct lt4_state); }
void lt4_reset(void *state) { memset(state, 0, sizeof(struct lt4_state)); }
void lt4_stats(const void *state, uint64_t out[4]) {
    const struct lt4_state *s = state;
    out[0] = s->samples; out[1] = s->active;
    out[2] = s->changed; out[3] = s->clips;
}

/* The baseline's physical signal delay is 128; the exported linear tap's
 * signal delay is 64. Delay the linear tap by 64 to match the baseline.
 * The render bank covers the same 512-sample horizon with a fixed 4-sample spacing.
 * The blocking channel uses (mic0 - mic1)/2, with a 16-tap causal history.
 * All histories are indexed relative to the already delayed baseline.
 */
int lt4_process(void *state, const int16_t *mic, const int16_t *render,
                const int16_t *baseline, const float *linear, int16_t *output,
                size_t frames) {
    struct lt4_state *s = state;
    if (!s || !mic || !render || !baseline || !linear || !output) return -1;
    for (size_t i = 0; i < frames; ++i) {
        float x[TAPS];
        const uint64_t n = s->samples;
        const unsigned p = (unsigned)(n & (RING-1u));
        const float base = (float)baseline[i] / 32768.0f;
        if (!isfinite(linear[i]) || linear[i] < -1.0f || linear[i] > 1.0f) return -2;
        s->r[p] = (float)render[i] / 32768.0f;
        s->d[p] = ((float)mic[2*i] - (float)mic[2*i+1]) / 65536.0f;
        s->l[p] = linear[i];
        float r_energy = 0.0f, energy = 0.0f, predicted = 0.0f;
        for (unsigned k = 0; k < RENDER_TAPS; ++k) {
            x[k] = s->r[(p - 128u - RENDER_STRIDE*k) & (RING-1u)];
            r_energy += x[k]*x[k];
        }
        for (unsigned k = 0; k < BLOCK_TAPS; ++k)
            x[RENDER_TAPS+k] = s->d[(p - 128u - k) & (RING-1u)];
        output[i] = baseline[i];
        if (r_energy > EPS && n >= 128u) {
            const float delta = s->l[(p - 64u) & (RING-1u)] - base;
            for (unsigned k = 0; k < TAPS; ++k) {
                predicted += s->w[k]*x[k]; energy += x[k]*x[k];
            }
            const float error = delta - predicted;
            /* Use only the prior power state for the blend. The coefficient
             * update is closed-loop NLMS driven by the current prediction
             * error; max restoration 1/2, never a unity override. */
            const float alpha = 0.5f*s->error_power /
                (s->error_power + s->predict_power + EPS);
            const float y = base + alpha*error;
            const float step = MU*error/(energy + EPS);
            if (!isfinite(y) || !isfinite(step) || alpha < 0.0f || alpha > 0.5f) return -3;
            for (unsigned k = 0; k < TAPS; ++k) {
                s->w[k] += step*x[k];
                if (!isfinite(s->w[k])) return -4;
            }
            s->error_power = SMOOTH*s->error_power + (1.0f-SMOOTH)*error*error;
            s->predict_power = SMOOTH*s->predict_power + (1.0f-SMOOTH)*predicted*predicted;
            if (!isfinite(s->error_power) || !isfinite(s->predict_power)) return -5;
            /* Clip before conversion, use round-half-away-from-zero. */
            float v = y*32768.0f;
            if (v > 32767.0f) { v = 32767.0f; ++s->clips; }
            if (v < -32768.0f) { v = -32768.0f; ++s->clips; }
            /* At bounds use integer conversion without overflowing int16. */
            int32_t q = (int32_t)(v >= 0.0f ? v + 0.5f : v - 0.5f);
            if (q > 32767) q = 32767;
            if (q < -32768) q = -32768;
            output[i] = (int16_t)q;
            ++s->active;
        } else {
            /* Exact baseline pass-through when render history is silent. */
            s->error_power *= SMOOTH;
            s->predict_power *= SMOOTH;
        }
        if (output[i] != baseline[i]) ++s->changed;
        ++s->samples;
    }
    return 0;
}

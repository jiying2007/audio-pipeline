/* Known delay step with an independent wideband interferer after the step. */
#include "audio_pipeline/audio_pipeline.h"
#include <stdio.h>
#include <stdint.h>

static _Alignas(AP_PIPELINE_STATE_ALIGNMENT) unsigned char state[AP_PIPELINE_STATE_MAX_BYTES];

static int16_t sample(uint32_t *seed) {
    uint32_t x = *seed;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *seed = x;
    return (int16_t)((int32_t)(x >> 17) - 16384);
}

static int run(float gain) {
    ap_config_t c = ap_config_default(AP_PROFILE_CALL);
    ap_pipeline_t *p = NULL;
    ap_metrics_t m;
    int16_t history[2048] = {0}, render[160], mic[160], out[160];
    uint32_t far = 1212, near = 77303, pos = 0;
    c.mic_channels = 1;
    c.stages &= ~AP_STAGE_BF;
    if (c.io_sample_rate_hz != 16000 || c.internal_sample_rate_hz != 16000 ||
        c.initial_delay_ms != 40 || ap_pipeline_init(state, sizeof(state), &c, &p) != AP_OK)
        return 2;
    for (unsigned frame = 0; frame < 600; ++frame) {
        unsigned delay = frame < 200 ? 640 : 1280;
        for (unsigned i = 0; i < 160; ++i, ++pos) {
            render[i] = sample(&far);
            history[pos & 2047u] = render[i];
            mic[i] = (int16_t)(0.25f*history[(pos-delay) & 2047u] +
                               (frame < 200 ? 0.0f : gain*sample(&near)));
        }
        if (ap_pipeline_push_render(p, render, 160) != AP_OK ||
            ap_pipeline_process_capture(p, mic, 160, out) != AP_OK) return 3;
        if (frame == 199 || frame == 599) {
            ap_pipeline_get_metrics(p, &m);
            printf("%.2f %u %u %llu %llu\n", gain, frame+1, m.estimated_delay_ms,
                   (unsigned long long)m.delay_jumps, (unsigned long long)m.aec_resets);
        }
    }
    return 0;
}

int main(void) {
    int rc = run(0.0f);
    return rc ? rc : run(0.30f);
}

/* SYNC-12. Observation only, never a timing benchmark. */
#include "audio_pipeline/audio_pipeline.h"
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define PI_F 3.14159265358979323846f
static _Alignas(AP_PIPELINE_STATE_ALIGNMENT) unsigned char state[AP_PIPELINE_STATE_MAX_BYTES];
static int16_t last[16000];

int main(int argc, char **argv) {
    if (argc != 2) return 1;
    const int full = !strcmp(argv[1], "full");
    const int wrap_far = !strcmp(argv[1], "far");
    const int wrap_near = !strcmp(argv[1], "near");
    const int broad = !strcmp(argv[1], "broad");
    const int no_drift = !strcmp(argv[1], "no_drift");
    const int aligned = !strcmp(argv[1], "aligned");
    if (!full && !wrap_far && !wrap_near && !broad && !no_drift && !aligned &&
        strcmp(argv[1], "front")) return 1;
    ap_config_t c = ap_config_default(AP_PROFILE_CALL);
    if (c.internal_sample_rate_hz != 16000 || c.io_sample_rate_hz != 16000 ||
        c.mic_channels != 2 || c.initial_delay_ms != 40) return 2;
    if (!full) c.stages &= AP_STAGE_HPF | AP_STAGE_BF | AP_STAGE_SYNC;
    if (no_drift) c.enable_clock_drift_compensation = 0;
    if (aligned) c.initial_delay_ms = 0;
    ap_pipeline_t *p = NULL;
    if (ap_pipeline_init(state, sizeof(state), &c, &p) != AP_OK) return 3;
    ap_metrics_t m = {0}, start = {0};
    uint32_t rng = 1212u;
    double error = 0;
    unsigned count = 0;
    int16_t mic[320], render[160], out[160];
    for (unsigned f = 0; f < 100000; ++f) {
        for (unsigned i = 0; i < 160; ++i) {
            unsigned s = f*160 + i, k = s % 16000;
            rng = rng*1664525u + 1013904223u;
            float far = broad ? 0.18f*sqrtf(1.5f)*((float)(rng >> 8)/8388608.0f - 1.0f) :
                0.18f*sinf(2.0f*PI_F*733.0f*(float)(wrap_far ? k : s)/16000.0f);
            float near = 0.08f*sinf(2.0f*PI_F*211.0f*(float)(wrap_near ? k : s)/16000.0f);
            float noise = (float)((int)(s*1103515245u + 12345u) & 0xffff)/65535.0f - 0.5f;
            render[i] = (int16_t)(far*32767.0f);
            mic[2*i] = (int16_t)((near+0.20f*far+0.02f*noise)*32767.0f);
            mic[2*i+1] = (int16_t)((near+0.18f*far+0.02f*noise)*32767.0f);
            if (s >= 16000) {
                double delta = render[i] - last[k];
                error += delta*delta;
                ++count;
            }
            last[k] = render[i];
        }
        if (ap_pipeline_push_render(p, render, 160) != AP_OK ||
            ap_pipeline_process_capture(p, mic, 160, out) != AP_OK) return 4;
        ap_pipeline_get_metrics(p, &m);
        if (full && m.delay_jumps != m.aec_resets) return 5;
        if ((f+1)%10000 == 0) {
            printf("%u %llu %llu %llu %u %.9f\n", (f+1)/100,
                   (unsigned long long)(m.reference_sample_slips-start.reference_sample_slips),
                   (unsigned long long)(m.delay_jumps-start.delay_jumps),
                   (unsigned long long)(m.aec_resets-start.aec_resets),
                   m.estimated_delay_ms, sqrt(error/count));
            start = m;
            count = 0;
            error = 0;
        }
    }
    return 0;
}

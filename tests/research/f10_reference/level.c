/* FE-F10-13-L. PCM stays in process; emit frame aggregates only. */
#include "audio_pipeline/audio_pipeline.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#ifndef F10_LEVEL_RATE
#define F10_LEVEL_RATE 48000
#endif
enum { frame_samples = F10_LEVEL_RATE / 100 };

static _Alignas(AP_PIPELINE_STATE_ALIGNMENT) unsigned char memory[AP_PIPELINE_STATE_MAX_BYTES];

int main(int argc, char **argv) {
    if (argc != 3 || (strcmp(argv[1], "call") && strcmp(argv[1], "assistant")) ||
        (strcmp(argv[2], "on") && strcmp(argv[2], "off"))) return 1;
    ap_config_t cfg = ap_config_default(strcmp(argv[1], "call") ?
                                       AP_PROFILE_ASSISTANT : AP_PROFILE_CALL);
    if (!(cfg.stages & AP_STAGE_AGC) || !(cfg.stages & AP_STAGE_VAD) ||
        !(cfg.stages & AP_STAGE_SYNC) || !(cfg.stages & AP_STAGE_NS) ||
        cfg.internal_sample_rate_hz != 16000) return 2;
    cfg.io_sample_rate_hz = F10_LEVEL_RATE;
    cfg.mic_channels = 1;
    cfg.stages &= ~AP_STAGE_BF;
    if (!strcmp(argv[2], "off")) cfg.stages &= ~AP_STAGE_AGC;
    ap_pipeline_t *p = NULL;
    if (ap_pipeline_init(memory, sizeof(memory), &cfg, &p) != AP_OK) return 3;
    uint64_t frames = 0;
    for (;;) {
        int16_t mic[frame_samples], render[frame_samples] = {0}, output[frame_samples];
        const size_t bytes = fread(mic, 1, sizeof(mic), stdin);
        if (!bytes && feof(stdin) && !ferror(stdin)) break;
        if (bytes != sizeof(mic)) return 4;
        if (ap_pipeline_push_render(p, render, frame_samples) != AP_OK ||
            ap_pipeline_process_capture(p, mic, frame_samples, output) != AP_OK) return 5;
        ap_metrics_t m;
        ap_pipeline_get_metrics(p, &m);
        if (m.processed_frames != ++frames || m.far_end_active || m.double_talk_active) return 6;
        double energy = 0;
        int peak = 0, rails = 0;
        for (int i = 0; i < frame_samples; ++i) {
            const int x = output[i], magnitude = x < 0 ? -x : x;
            energy += (double)x*x;
            if (peak < magnitude) peak = magnitude;
            rails += x == INT16_MAX || x == INT16_MIN;
        }
        const double row[] = {m.input_rms_dbfs, m.noise_rms_dbfs, m.vad_active,
                              m.vad_probability, energy, peak, rails, cfg.limiter_dbfs};
        if (fwrite(row, sizeof(row), 1, stdout) != 1) return 7;
#ifdef F10_SYNTHETIC_COMPARE
        if (fwrite(output, sizeof(output), 1, stdout) != 1) return 7;
#endif
    }
    return frames && !fflush(stdout) ? 0 : 8;
}

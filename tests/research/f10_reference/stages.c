#include "audio_pipeline/audio_pipeline.h"
#include <stdio.h>
#include <string.h>

static _Alignas(AP_PIPELINE_STATE_ALIGNMENT) unsigned char state[AP_PIPELINE_STATE_MAX_BYTES];

int main(int argc, char **argv) {
    const unsigned stages[] = {AP_STAGE_HPF, AP_STAGE_SYNC | AP_STAGE_AEC,
                               AP_STAGE_RES, AP_STAGE_NS, AP_STAGE_AGC};
    if (argc != 3 || (strcmp(argv[1], "call") && strcmp(argv[1], "assistant"))) return 1;
    ap_config_t cfg = ap_config_default(strcmp(argv[1], "call") ?
                                        AP_PROFILE_ASSISTANT : AP_PROFILE_CALL);
    cfg.io_sample_rate_hz = cfg.internal_sample_rate_hz = 16000;
    cfg.mic_channels = 1;
    cfg.initial_delay_ms = 0;
    cfg.enable_delay_tracking = cfg.enable_clock_drift_compensation = 0;
    cfg.stages = 0;
    if (!strcmp(argv[2], "floor35")) {
        cfg.stages = AP_STAGE_HPF | AP_STAGE_SYNC | AP_STAGE_AEC | AP_STAGE_RES | AP_STAGE_NS;
        cfg.ns_floor = 0.35f;
    } else if (strlen(argv[2]) == 1 && argv[2][0] >= '0' && argv[2][0] <= '4') {
        for (int i = 0; i <= argv[2][0] - '0'; ++i) cfg.stages |= stages[i];
    } else {
        /* Keep the NS window, tracker and overlap-add active in all four arms. */
        if (strcmp(argv[2], "flat") && strcmp(argv[2], "ns") && strcmp(argv[2], "freq"))
            return 1;
        cfg.stages = AP_STAGE_HPF | AP_STAGE_SYNC | AP_STAGE_AEC | AP_STAGE_NS;
        if (!strcmp(argv[2], "freq")) cfg.stages |= AP_STAGE_RES;
        if (strcmp(argv[2], "ns")) cfg.ns_floor = 1.0f;
    }
    ap_pipeline_t *p = NULL;
    if (ap_pipeline_init(state, sizeof(state), &cfg, &p) != AP_OK ||
        ap_pipeline_frame_samples(p) != 160) return 2;
    for (int frame = 0; frame < 400; ++frame) {
        int16_t pair[320], out[160];
        if (fread(pair, sizeof(pair), 1, stdin) != 1) return 3;
        if ((cfg.stages & AP_STAGE_SYNC) &&
            ap_pipeline_push_render(p, pair + 160, 160) != AP_OK) return 4;
        if (ap_pipeline_process_capture(p, pair, 160, out) != AP_OK) return 5;
        if (fwrite(out, sizeof(out), 1, stdout) != 1) return 6;
    }
    return fgetc(stdin) == EOF && !ferror(stdin) && !fflush(stdout) ? 0 : 7;
}

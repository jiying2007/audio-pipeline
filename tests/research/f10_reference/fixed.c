/* Emit only the pre-NS state and matching floating point reference output.
 * The caller supplies synthetic PCM and never records intermediate audio. */
#include "core/ap_pipeline_internal.h"
#include <stdio.h>
#include <string.h>

static _Alignas(AP_PIPELINE_STATE_ALIGNMENT) unsigned char memory[AP_PIPELINE_STATE_MAX_BYTES];

int main(int argc, char **argv) {
    if (argc != 2 || (strcmp(argv[1], "call") && strcmp(argv[1], "assistant"))) return 1;
    ap_config_t cfg = ap_config_default(strcmp(argv[1], "call") ?
                                        AP_PROFILE_ASSISTANT : AP_PROFILE_CALL);
    cfg.io_sample_rate_hz = cfg.internal_sample_rate_hz = 16000;
    cfg.mic_channels = 1;
    cfg.initial_delay_ms = 0;
    cfg.enable_delay_tracking = cfg.enable_clock_drift_compensation = 0;
    cfg.stages = AP_STAGE_HPF | AP_STAGE_SYNC | AP_STAGE_AEC | AP_STAGE_RES | AP_STAGE_NS;
    ap_pipeline_t *p = NULL;
    if (ap_pipeline_init(memory, sizeof(memory), &cfg, &p) != AP_OK ||
        p->internal_frame != 160 || p->quality != AP_QUALITY_FULL) return 2;
    for (int frame = 0; frame < 400; ++frame) {
        int16_t pair[320], output[160];
        if (fread(pair, sizeof(pair), 1, stdin) != 1) return 3;
        if (ap_pipeline_push_render(p, pair + 160, 160) != AP_OK ||
            ap_pipeline_process_capture(p, pair, 160, output) != AP_OK) return 4;
        const float controls[] = {cfg.ns_floor, p->metrics.far_end_active,
                                  p->metrics.double_talk_active};
        if (fwrite(controls, sizeof(controls), 1, stdout) != 1 ||
            fwrite(p->aec_out, sizeof(float), 160, stdout) != 160 ||
            fwrite(p->echo_estimate, sizeof(float), 160, stdout) != 160 ||
            fwrite(p->processed, sizeof(float), 160, stdout) != 160) return 5;
    }
    return fgetc(stdin) == EOF && !ferror(stdin) && !fflush(stdout) ? 0 : 6;
}

/* FE-F10-REF-03. The physical render stays active during a missing packet. */
#include "audio_pipeline/audio_modules.h"
#include "audio_pipeline/audio_pipeline.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static _Alignas(AP_PIPELINE_STATE_ALIGNMENT) unsigned char state[AP_PIPELINE_STATE_MAX_BYTES];

int main(int argc, char **argv) {
    if (argc != 3) return 1;
    const int pause = !strcmp(argv[1], "pause");
    const int intact = !strcmp(argv[1], "intact");
    if (!pause && !intact && strcmp(argv[1], "zero")) return 1;
    int gap = 0;
    const char *lengths[] = {"1", "2", "3", "10", "100"};
    for (size_t i = 0; i < sizeof(lengths) / sizeof(*lengths); ++i)
        if (!strcmp(argv[2], lengths[i])) gap = atoi(lengths[i]);
    if (!gap) return 1;
    const ap_module_aec_config_t cfg = {16000, 48, 1, 0.22f};
    ap_aec_module_t *aec = NULL;
    if (ap_module_aec_init(state, sizeof(state), &cfg, &aec) != AP_OK) return 2;
    for (int frame = 0; frame < 400; ++frame) {
        int16_t pair[320];
        float mic[160], ref[160], out[160], echo[160];
        ap_module_aec_result_t result;
        const int lost = !intact && frame >= 200 && frame < 200 + gap;
        if (fread(pair, sizeof(pair), 1, stdin) != 1) return 3;
        for (int i = 0; i < 160; ++i) {
            mic[i] = pair[i] / 32768.0f;
            ref[i] = lost ? 0.0f : pair[i + 160] / 32768.0f;
        }
        if (ap_module_aec_process(aec, mic, ref, out, echo, 160, !(lost && pause),
                                  0, &result) != AP_OK) return 4;
        if (fwrite(out, sizeof(out), 1, stdout) != 1) return 5;
    }
    return fgetc(stdin) == EOF && !ferror(stdin) && !fflush(stdout) ? 0 : 6;
}

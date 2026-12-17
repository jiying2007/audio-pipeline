/* FE-F10-485, offline 16 kHz dual microphone call. */
#include "audio_pipeline/audio_pipeline.h"
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static float spatial_gain(const int16_t *mic, const int16_t *ref) {
    float side = 0, mid = 1;
    for (int i = 0; i < 160; ++i) {
        if (ref[i]) return 1;
        float a = mic[2*i], b = mic[2*i+1];
        side += (a-b)*(a-b);
        mid += (a+b)*(a+b);
    }
    float ratio = side/mid;
    return fmaxf(0.008f, fminf(1, 1.0f - 10.0f*ratio));
}

int main(int argc, char **argv) {
    _Alignas(16) static unsigned char state[AP_PIPELINE_STATE_MAX_BYTES];
    ap_pipeline_t *p = NULL;
    ap_config_t cfg = ap_config_default(AP_PROFILE_CALL);
    if (argc != 5 || strlen(argv[1]) != 1 || !strchr("012", argv[1][0])) return 1;
    int mode = argv[1][0]-'0';
    if (mode) cfg.initial_delay_ms = 0;
    if (cfg.mic_channels != 2 || cfg.io_sample_rate_hz != 16000 ||
        ap_pipeline_init(state, sizeof state, &cfg, &p) != AP_OK ||
        ap_pipeline_frame_samples(p) != 160) return 2;
    FILE *mic = fopen(argv[2], "rb"), *ref = fopen(argv[3], "rb");
    if (!mic || !ref) return 3;
    FILE *out = fopen(argv[4], "wb");
    if (!out) return 4;
    int16_t x[320], r[160], y[160];
    float gain = 1;
    for (;;) {
        size_t a = fread(x, 1, sizeof x, mic), b = fread(r, 1, sizeof r, ref);
        if (ferror(mic) || ferror(ref)) return 5;
        if (!a && !b) break;
        if (a != sizeof x || b != sizeof r) return 6;
        if (ap_pipeline_push_render(p, r, 160) != AP_OK ||
            ap_pipeline_process_capture(p, x, 160, y) != AP_OK) return 7;
        if (mode == 2) {
            for (int i = 0; i < 160; ++i) y[i] = (int16_t)lrintf(y[i]*gain);
            gain = spatial_gain(x, r);
        }
        if (fwrite(y, 1, sizeof y, out) != sizeof y) return 8;
    }
    fclose(mic);
    fclose(ref);
    return fclose(out) != 0;
}

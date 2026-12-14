/* FE-F10-57. Research probe only. Output is before PCM quantization. */
#include "core/ap_pipeline_internal.h"
#include "../rolling_path.c"
#include "delay.inc"

typedef struct {
    ap_ns_state_t ns;
    float history[20];
    unsigned cursor;
    int center;
} peak_branch;

#define ap_ns_init peak_init
#define ap_ns_process peak_process
#include "branch.inc"
#undef ap_ns_init
#undef ap_ns_process

typedef struct {
    _Alignas(AP_PIPELINE_STATE_ALIGNMENT) ap_pipeline_t core;
    peak_branch branch;
    rolling_path shadow;
    double tail[HISTORY], pending[FRAME], mic_power;
    float protected[FRAME];
} stream;

static int start(stream *s, int assistant) {
    memset(s, 0, sizeof(*s));
    ap_config_t cfg = ap_config_default(assistant ? AP_PROFILE_ASSISTANT : AP_PROFILE_CALL);
    cfg.io_sample_rate_hz = cfg.internal_sample_rate_hz = 16000;
    cfg.mic_channels = 1;
    cfg.initial_delay_ms = 0;
    cfg.enable_delay_tracking = cfg.enable_clock_drift_compensation = 0;
    cfg.stages = AP_STAGE_HPF | AP_STAGE_SYNC | AP_STAGE_AEC | AP_STAGE_RES | AP_STAGE_NS;
    ap_pipeline_t *p = NULL;
    peak_init(&s->branch.ns, FRAME);
    return ap_pipeline_init(&s->core, sizeof(s->core), &cfg, &p) != AP_OK ||
           p != &s->core || p->internal_frame != FRAME || p->quality != AP_QUALITY_FULL;
}

/* Caller owns the input, output and optional offline trace. */
int stream_step(stream *s, const int16_t *pair, float *out, float *trace) {
    ap_pipeline_t *p = &s->core;
    int16_t unused[FRAME];
    ap_ns_result_t result;
    if (ap_pipeline_push_render(p, pair+FRAME, FRAME) != AP_OK ||
        ap_pipeline_process_capture(p, pair, FRAME, unused) != AP_OK) return -1;
    float *y = s->protected;
    peak_process(&s->branch.ns, AP_ENHANCE_FULL, p->cfg.ns_floor,
                 p->aec_out, p->echo_estimate, y, FRAME, 1, p->metrics.far_end_active,
                 p->metrics.double_talk_active, &result);
    if (trace) {
        memcpy(trace, p->processed, FRAME*sizeof(float));
        memcpy(trace+FRAME, y, FRAME*sizeof(float));
    }
    const int limited = energy(y) > energy(p->processed)*pow(10., .03);
    if (constrain(s->tail, p->processed, y)) return -1;
    memcpy(out, y, FRAME*sizeof(float));
    int changed = 0;
    if (limited) {
        double a = 0, b = energy(y), c = 0;
        for (unsigned i = 0; i < FRAME; ++i) {
            a += s->pending[i]*s->pending[i];
            c += s->pending[i]*y[i];
        }
        if (a > 0 && 2*a <= s->mic_power && c > 0 && 2*c*c >= a*b) {
            const double gain = sqrt(b/a)*(1-2*FLT_EPSILON);
            for (unsigned i = 0; i < FRAME; ++i) out[i] = (float)(s->pending[i]*gain);
            changed = 1;
        }
    }
    rolling_step(&s->shadow, pair, pair+FRAME, s->pending);
    s->mic_power = 0;
    for (unsigned i = 0; i < FRAME; ++i) s->mic_power += (double)pair[i]*pair[i];
    return changed;
}

int main(int argc, char **argv) {
    static stream s, other;
    int16_t pair[2*FRAME], silence[2*FRAME] = {0};
    float out[FRAME], trace[2*FRAME], quiet[FRAME];
    if (argc != 2) return 1;
    int test = !strcmp(argv[1], "isolation");
    if (!test && strcmp(argv[1], "call") && strcmp(argv[1], "assistant")) return 1;
    if (start(&s, !strcmp(argv[1], "assistant")) || start(&other, 0)) return 2;
    if (test) {
        for (int j = 0; j < 7600; ++j) {
            for (unsigned i = 0; i < 2*FRAME; ++i)
                pair[i] = (int16_t)((j*719+i*2137)%32001-16000);
            if (stream_step(&s, pair, out, NULL) < 0 ||
                stream_step(&other, silence, quiet, NULL) != 0) return 6;
            for (unsigned i = 0; i < FRAME; ++i)
                if (quiet[i] != 0 || !isfinite(out[i])) return 7;
        }
        if (start(&s, 0) || start(&other, 0)) return 8;
        for (int j = 0; j < 64; ++j) {
            int a = stream_step(&s, pair, out, NULL);
            int b = stream_step(&other, pair, quiet, NULL);
            if (a < 0 || b != a || memcmp(out, quiet, sizeof(out))) return 9;
        }
        return 0;
    }
    for (unsigned j = 0; j < 400; ++j) {
        if (fread(pair, sizeof(pair), 1, stdin) != 1) return 3;
        int changed = stream_step(&s, pair, out, trace);
        if (changed < 0) return 4;
        double flag = changed;
        if (fwrite(trace, sizeof(trace), 1, stdout) != 1 ||
            fwrite(s.protected, sizeof(s.protected), 1, stdout) != 1 ||
            fwrite(out, sizeof(out), 1, stdout) != 1 ||
            fwrite(s.pending, sizeof(s.pending), 1, stdout) != 1 ||
            fwrite(&flag, sizeof(flag), 1, stdout) != 1) return 5;
    }
    return fgetc(stdin) == EOF && !ferror(stdin) && !fflush(stdout) ? 0 : 10;
}

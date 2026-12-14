#include "core/ap_pipeline_internal.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int pcm;

static _Alignas(AP_PIPELINE_STATE_ALIGNMENT) unsigned char state[AP_PIPELINE_STATE_MAX_BYTES];

#define check(ok) verify((ok), __LINE__)
static void verify(int ok, int line) {
    if (!ok) {
        fprintf(stderr, "Invalid FE-F10-REF-01 measurement at %d\n", line);
        exit(EXIT_FAILURE);
    }
}

static void run(int gap, int silence) {
    ap_config_t cfg = ap_config_default(AP_PROFILE_CALL);
    ap_pipeline_t *p = NULL;
    cfg.mic_channels = 1;
    cfg.stages &= ~AP_STAGE_BF;
    cfg.io_sample_rate_hz = cfg.internal_sample_rate_hz = 16000;
    cfg.enable_delay_tracking = cfg.enable_clock_drift_compensation = 0;
    cfg.initial_delay_ms = 0;
    check(ap_pipeline_init(state, sizeof(state), &cfg, &p) == AP_OK);
    check(p->internal_frame == 160 && (cfg.stages & AP_STAGE_SYNC) && (cfg.stages & AP_STAGE_AEC));
    for (int t = -60; t <= gap; ++t) {
        int16_t render[160], mic[160], out[160];
        int missing = t >= 0 && t < gap;
        for (int i = 0; i < 160; ++i) {
            render[i] = missing ? 0 : (int16_t)(12000 * sin(0.18 * i + t));
            mic[i] = (int16_t)(700 * sin(0.09 * i + t) + render[i] / 4);
        }
        if (!missing || silence)
            check(ap_pipeline_push_render(p, render, 160) == AP_OK);
        /* Snapshot before processing: reference shares scratch with work. */
        ap_sync_state_t copy = p->sync;
        float ref[160];
        check(!ap_sync_get_reference(&copy, 160, ref));
        double energy = 0;
        for (int i = 0; i < 160; ++i) energy += ref[i] * ref[i];
        check(ap_pipeline_process_capture(p, mic, 160, out) == AP_OK);
        if (pcm) {
            check(fwrite(out, sizeof(out), 1, stdout) == 1);
            continue;
        }
        if (t >= 0) {
            ap_metrics_t m;
            ap_pipeline_get_metrics(p, &m);
            check(isfinite(energy));
            if (silence && missing) check(energy == 0);
            if (!missing) check(energy > 0);
            printf("%s,%d,%d,%.8f,%llu,%d,%d,%d,%.3f\n",
                   silence ? "zero" : "gap", gap, t, energy / 160,
                   (unsigned long long)m.render_underruns, m.far_end_active,
                   m.double_talk_active, m.erle_valid, m.output_rms_dbfs);
        }
    }
}

int main(int argc, char **argv) {
    const int gaps[] = {1, 2, 3, 10, 100};
    pcm = argc == 2 && strcmp(argv[1], "--pcm") == 0;
    check(argc == 1 || pcm);
    if (!pcm) puts("mode,length,offset,ref_power,underruns,far,dt,erle_valid,out_dbfs");
    for (unsigned i = 0; i < sizeof(gaps) / sizeof(*gaps); ++i) {
        run(gaps[i], 0);
        run(gaps[i], 1);
    }
    return 0;
}

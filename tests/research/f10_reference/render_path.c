/* GAP-28. Linux worker and direct push paths, synthetic frame IDs only. */
#define _POSIX_C_SOURCE 200809L
#include "audio_pipeline/audio_runtime.h"
#include "core/ap_pipeline_internal.h"
#include "render_slots.h"
#include <stdio.h>
#include <string.h>
#include <time.h>

enum { NORMAL, SILENT, ABSENT, RESET, LATE, TIMED, SKIP, CATCHUP, COUNT };
enum { N = 12, GAP = 5 };
static _Alignas(AP_PIPELINE_STATE_ALIGNMENT) unsigned char pm[AP_PIPELINE_STATE_MAX_BYTES];
static _Alignas(AP_RUNTIME_STATE_ALIGNMENT) unsigned char rm[AP_RUNTIME_STATE_MAX_BYTES];
static ap_pipeline_t *pipeline;
static struct { float sample; uint64_t written; int far, dt; } seen[N];
static unsigned received;
static int bad;

extern void __real_ap_aec_backend_process(ap_aec_state_t *, int, float, uint32_t,
    const float *, const float *, float *, float *, int, int, ap_aec_result_t *);

void __wrap_ap_aec_backend_process(ap_aec_state_t *s, int enabled, float mu, uint32_t n,
    const float *mic, const float *ref, float *out, float *echo, int far, int dt,
    ap_aec_result_t *result) {
    if (received >= N || n != 160 || !enabled || s != &pipeline->aec) {
        bad = 1;
    } else {
        for (unsigned i = 1; i < n; ++i)
            if (ref[i] != ref[0]) bad = 1;
        seen[received].sample = ref[0];
        seen[received].written = pipeline->sync.render_total;
        seen[received].far = far;
        seen[received++].dt = dt;
    }
    __real_ap_aec_backend_process(s, enabled, mu, n, mic, ref, out, echo, far, dt, result);
}

static void fill(int16_t *render, int id) {
    for (int i = 0; i < 160; ++i) render[i] = (int16_t)(1024*id);
}

static void drain_events(ap_runtime_t *rt, unsigned *missing, unsigned *boundary) {
    ap_event_t event;
    while (ap_runtime_receive_event(rt, &event) == AP_OK) {
        if (event.kind == AP_EVENT_RENDER_MISSING) *missing += event.count;
        if (event.kind == AP_EVENT_STREAM_DISCONTINUITY) *boundary += event.count;
    }
}

static int16_t outputs[N][160];
static int run(int mode, int delay, int arrivals) {
    int16_t mic[160] = {0}, render[160], out[160];
    render_slots slots;
    slot_reset(&slots, 1);
    ap_config_t cfg = ap_config_default(AP_PROFILE_CALL);
    cfg.io_sample_rate_hz = cfg.internal_sample_rate_hz = 16000;
    cfg.mic_channels = 1;
    cfg.stages = AP_STAGE_SYNC | AP_STAGE_AEC;
    cfg.initial_delay_ms = delay;
    cfg.enable_delay_tracking = cfg.enable_clock_drift_compensation = 0;
    received = bad = 0;
    if (ap_pipeline_init(pm, sizeof(pm), &cfg, &pipeline) != AP_OK) return 2;
    ap_runtime_t *rt = NULL;
    ap_runtime_metrics_t metrics = {0};
    unsigned missing = 0, boundary = 0;
    if (mode < SKIP) {
        ap_runtime_config_t rc = ap_runtime_config_default();
        ap_runtime_options_t opt = ap_runtime_options_default();
        if (ap_runtime_open(rm, sizeof(rm), pipeline, &rc, &opt, &rt) != AP_OK) return 3;
        ap_frame_metadata_t invalid = {0};
        if (ap_runtime_submit_frame(rt, mic, NULL, &invalid) != AP_EINVAL) return 4;
        if (ap_runtime_start(rt) != AP_OK) return 5;
    } else if (ap_pipeline_push_render(pipeline, NULL, 160) != AP_EINVAL) return 6;
    for (int i = 0; i < N; ++i) {
        fill(render, i+1);
        if (arrivals != -2)
            for (int j = 0; j < 160; ++j)
                mic[j] = (int16_t)(((i*160+j)*197)%4096-2048);
        if (!rt) {
            if (mode == CATCHUP && i == GAP+1) {
                fill(render, GAP+1);
                if (ap_pipeline_push_render(pipeline, render, 160) != AP_OK) return 7;
                fill(render, i+1);
            }
            if (i != GAP && ap_pipeline_push_render(pipeline, render, 160) != AP_OK) return 8;
            if (ap_pipeline_process_capture(pipeline, mic, 160, out) != AP_OK) return 9;
            continue;
        }
        ap_frame_metadata_t md = {0};
        md.struct_size = sizeof(md);
        md.api_version = AP_RUNTIME_API_VERSION;
        md.stream_sequence = i+1;
        const int16_t *source = render;
        if (i == GAP) {
            if (mode == SILENT) fill(render, 0);
            if (mode == ABSENT || mode == RESET || mode == LATE) source = NULL;
            if (mode == RESET) {
                md.flags = AP_FRAME_RENDER_DISCONTINUITY;
                md.lost_render_frames = 3;
            }
        }
        if (mode == LATE && i == GAP+1) {
            fill(render, GAP+1);
            md.stream_sequence = GAP;
        }
        if (mode == TIMED) {
            md.flags = AP_FRAME_CAPTURE_TIMESTAMP_VALID | AP_FRAME_RENDER_TIMESTAMP_VALID;
            md.render_timestamp_ns = 1000000000ull + i*10000000ull;
            md.capture_timestamp_ns = md.render_timestamp_ns+10000000ull;
        }
        if (arrivals >= 0) {
            if (i != GAP || arrivals == 0) {
                if (!slot_put(&slots, 1, i+1, render)) return 16;
            }
            if (arrivals > 0 && i == GAP+arrivals) {
                fill(render, GAP+1);
                if (slot_put(&slots, 1, GAP+1, render) != (arrivals <= 2)) return 17;
            }
            source = slot_take(&slots);
        }
        if (ap_runtime_submit_frame(rt, mic, source, &md) != AP_OK) return 10;
        ap_status_t status = AP_EEMPTY;
        const struct timespec wait = {0, 1000000L};
        for (int retry = 0; retry < 1000 && status == AP_EEMPTY; ++retry) {
            status = ap_runtime_receive(rt, out, NULL);
            if (status == AP_EEMPTY) nanosleep(&wait, NULL);
        }
        if (status != AP_OK) return 11;
        memcpy(outputs[i], out, sizeof(out));
        drain_events(rt, &missing, &boundary);
    }
    if (rt) {
        ap_runtime_stop(rt);
        metrics.struct_size = sizeof(metrics);
        metrics.api_version = AP_RUNTIME_API_VERSION;
        if (ap_runtime_read_metrics(rt, &metrics) != AP_OK) return 12;
        if (metrics.processed_frames != N || metrics.submitted_frames != N ||
            metrics.output_drop_events || metrics.input_full_events) return 15;
        drain_events(rt, &missing, &boundary);
        ap_runtime_deinit(rt);
    }
    if (bad || received != N) return 13;
    printf("%d %d %u %u %llu %llu %llu %llu %llu", mode, delay, missing, boundary,
           (unsigned long long)metrics.event_drop_events,
           (unsigned long long)metrics.render_gap_frames, (unsigned long long)metrics.timestamp_frames,
           (unsigned long long)pipeline->metrics.aec_resets,
           (unsigned long long)pipeline->metrics.render_underruns);
    for (int j = 0; j < N; ++j)
        printf(" %.9g %llu %d %d", 32.0*seen[j].sample,
               (unsigned long long)seen[j].written, seen[j].far, seen[j].dt);
    puts("");
    return 0;
}

static int buffer_test(void) {
    render_slots slots;
    int16_t frame[160] = {0};
    slot_reset(&slots, 1);
    if (!slot_put(&slots, 1, 1, frame) || slot_put(&slots, 1, 1, frame) ||
        slot_put(&slots, 1, 2, frame) || slot_put(&slots, 1, 0, frame)) return 18;
    slot_reset(&slots, 2);
    if (slot_put(&slots, 1, 1, frame) || slot_put(&slots, 2, 1, NULL) ||
        !slot_take(&slots) || !slot_take(&slots) || slot_take(&slots)) return 19;
    const int arrivals[] = {0,1,2,3,100,0};
    const int controls[] = {NORMAL,NORMAL,NORMAL,ABSENT,ABSENT,SILENT};
    for (int i = 0; i < 6; ++i) {
        int16_t baseline[N][160];
        int rc = run(controls[i], 20, -1);
        if (rc) return rc;
        memcpy(baseline, outputs, sizeof(outputs));
        rc = run(i == 5 ? SILENT : NORMAL, 0, arrivals[i]);
        if (rc) return rc;
        if (memcmp(baseline, outputs, sizeof(outputs))) return 20;
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--buffer")) return buffer_test();
    if (argc != 1) return 1;
    for (int d = 0; d <= 20; d += 20)
        for (int mode = 0; mode < COUNT; ++mode) {
            int rc = run(mode, d, -2);
            if (rc) return rc;
        }
    return fflush(stdout) ? 14 : 0;
}

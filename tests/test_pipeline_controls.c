#include "audio_pipeline/audio_pipeline.h"
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#if defined(_MSC_VER)
#define AP_ALIGN(N) __declspec(align(N))
#else
#define AP_ALIGN(N) _Alignas(N)
#endif

static AP_ALIGN(AP_PIPELINE_STATE_ALIGNMENT)
unsigned char state[AP_PIPELINE_STATE_MAX_BYTES];

static ap_pipeline_t *new_pipeline(ap_config_t *config) {
    ap_pipeline_t *pipeline = NULL;
    assert(ap_pipeline_init(state, sizeof(state), config, &pipeline) == AP_OK);
    assert(pipeline != NULL);
    return pipeline;
}

static void test_query_and_discontinuity_validation(void) {
    ap_config_t config = ap_config_default(AP_PROFILE_CALL);
    ap_pipeline_t *pipeline = new_pipeline(&config);
    ap_metrics_t metrics;

    assert(ap_pipeline_stages(NULL) == 0u);
    assert(ap_pipeline_notify_stream_discontinuity(NULL,
                                                    AP_DISCONTINUITY_CAPTURE_GAP,
                                                    1u) == AP_EINVAL);
    assert(ap_pipeline_notify_stream_discontinuity(pipeline, 0u, 0u) == AP_EINVAL);
    assert(ap_pipeline_notify_stream_discontinuity(pipeline, 1u << 31, 0u) == AP_EINVAL);

    assert(ap_pipeline_notify_stream_discontinuity(
               pipeline,
               AP_DISCONTINUITY_CAPTURE_GAP | AP_DISCONTINUITY_RENDER_GAP |
                   AP_DISCONTINUITY_CLOCK_RESET | AP_DISCONTINUITY_XRUN |
                   AP_DISCONTINUITY_CODEC_REOPEN | AP_DISCONTINUITY_ROUTE_CHANGE,
               7u) == AP_OK);
    ap_pipeline_get_metrics(pipeline, &metrics);
    assert(metrics.estimated_drift_ppm == 0.0f);
    assert(metrics.aec_convergence_frames == 0u);
    assert(metrics.aec_converged == 0u);
    assert(metrics.erle_valid == 0u);
}

static void test_tuning_validation(void) {
    ap_config_t config = ap_config_default(AP_PROFILE_CALL);
    ap_pipeline_t *pipeline = new_pipeline(&config);
    ap_tuning_t tuning;

    memset(&tuning, 0, sizeof(tuning));
    tuning.struct_size = sizeof(tuning);
    tuning.api_version = AP_PIPELINE_CONTROL_API_VERSION;
    tuning.mask = AP_TUNING_AEC_MU | AP_TUNING_NS_FLOOR |
                  AP_TUNING_AGC_TARGET | AP_TUNING_LIMITER;
    tuning.aec_mu = 0.12f;
    tuning.ns_floor = 0.25f;
    tuning.agc_target_dbfs = -15.0f;
    tuning.limiter_dbfs = -2.0f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_OK);

    assert(ap_pipeline_apply_tuning(NULL, &tuning) == AP_EINVAL);
    assert(ap_pipeline_apply_tuning(pipeline, NULL) == AP_EINVAL);

    tuning.struct_size = 0u;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);
    tuning.struct_size = sizeof(tuning);
    tuning.api_version = 0u;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);
    tuning.api_version = AP_PIPELINE_CONTROL_API_VERSION;
    tuning.mask = 0u;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);
    tuning.mask = 1u << 31;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);

    tuning.mask = AP_TUNING_AEC_MU;
    tuning.aec_mu = 0.0f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);
    tuning.aec_mu = NAN;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);
    tuning.aec_mu = 1.1f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);

    tuning.mask = AP_TUNING_NS_FLOOR;
    tuning.ns_floor = 0.01f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);
    tuning.ns_floor = INFINITY;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);

    tuning.mask = AP_TUNING_AGC_TARGET | AP_TUNING_LIMITER;
    tuning.agc_target_dbfs = -2.0f;
    tuning.limiter_dbfs = -3.0f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);
    tuning.agc_target_dbfs = -61.0f;
    tuning.limiter_dbfs = -2.0f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);
    tuning.agc_target_dbfs = -15.0f;
    tuning.limiter_dbfs = -0.05f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);
    tuning.agc_target_dbfs = NAN;
    tuning.limiter_dbfs = -2.0f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);

    /* Exact range edges are shared with the runtime command audit, so they must
     * be accepted here and rejected one step outside. */
    tuning.mask = AP_TUNING_AEC_MU;
    tuning.aec_mu = 0.001f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_OK);
    tuning.aec_mu = 1.0f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_OK);
    tuning.mask = AP_TUNING_NS_FLOOR;
    tuning.ns_floor = 0.02f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_OK);
    tuning.ns_floor = 1.0f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_OK);
    tuning.mask = AP_TUNING_AGC_TARGET | AP_TUNING_LIMITER;
    tuning.agc_target_dbfs = -60.0f;
    tuning.limiter_dbfs = -0.1f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_OK);
    /* Target and limiter must stay strictly ordered: an equal pair could never
     * reach target without clipping. */
    tuning.agc_target_dbfs = -3.0f;
    tuning.limiter_dbfs = -3.0f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_EINVAL);
}

static void test_tuning_survives_processing(void) {
    ap_config_t config = ap_config_default(AP_PROFILE_CALL);
    ap_pipeline_t *pipeline = new_pipeline(&config);
    int16_t mic[AP_MAX_IO_FRAME_SAMPLES * AP_MAX_MIC_CHANNELS] = {0};
    int16_t render[AP_MAX_IO_FRAME_SAMPLES] = {0};
    int16_t output[AP_MAX_IO_FRAME_SAMPLES] = {0};
    ap_tuning_t tuning;
    const size_t frames = ap_pipeline_frame_samples(pipeline);
    unsigned i;

    memset(&tuning, 0, sizeof(tuning));
    tuning.struct_size = sizeof(tuning);
    tuning.api_version = AP_PIPELINE_CONTROL_API_VERSION;
    tuning.mask = AP_TUNING_AGC_TARGET;
    tuning.agc_target_dbfs = -18.0f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_OK);

    for (i = 0u; i < 4u; ++i) {
        if (config.stages & AP_STAGE_SYNC)
            assert(ap_pipeline_push_render(pipeline, render, frames) == AP_OK);
        assert(ap_pipeline_process_capture(pipeline, mic, frames, output) == AP_OK);
    }

    assert(ap_pipeline_notify_stream_discontinuity(pipeline,
                                                    AP_DISCONTINUITY_CAPTURE_GAP,
                                                    1u) == AP_OK);
    if (config.stages & AP_STAGE_SYNC)
        assert(ap_pipeline_push_render(pipeline, render, frames) == AP_OK);
    assert(ap_pipeline_process_capture(pipeline, mic, frames, output) == AP_OK);
}

static void test_readback_round_trip(void) {
    ap_config_t config = ap_config_default(AP_PROFILE_CALL);
    ap_config_t readback;
    ap_pipeline_t *pipeline = new_pipeline(&config);
    ap_tuning_t tuning;
    ap_tuning_t applied;
    uint32_t i;

    assert(ap_pipeline_get_config(NULL, &readback) == AP_EINVAL);
    assert(ap_pipeline_get_config(pipeline, NULL) == AP_EINVAL);
    assert(ap_pipeline_get_config(pipeline, &readback) == AP_OK);
    assert(memcmp(&readback, &config, sizeof(config)) == 0);

    assert(ap_pipeline_get_tuning(NULL, &applied) == AP_EINVAL);
    assert(ap_pipeline_get_tuning(pipeline, NULL) == AP_EINVAL);

    /* The values the pipeline was initialized with are readable before any
     * tuning is applied. */
    memset(&applied, 0, sizeof(applied));
    assert(ap_pipeline_get_tuning(pipeline, &applied) == AP_OK);
    assert(applied.struct_size == sizeof(applied));
    assert(applied.api_version == AP_PIPELINE_CONTROL_API_VERSION);
    assert(applied.mask == (AP_TUNING_AEC_MU | AP_TUNING_NS_FLOOR |
                            AP_TUNING_AGC_TARGET | AP_TUNING_LIMITER));
    assert(applied.aec_mu == config.aec_mu);
    assert(applied.ns_floor == config.ns_floor);
    assert(applied.agc_target_dbfs == config.agc_target_dbfs);
    assert(applied.limiter_dbfs == config.limiter_dbfs);
    for (i = 0u; i < 8u; ++i) assert(applied.reserved[i] == 0u);

    /* Write then read must round-trip, unmasked fields must keep their
     * configured value, and the read-back must be reusable verbatim as the next
     * tuning request. */
    memset(&tuning, 0, sizeof(tuning));
    tuning.struct_size = sizeof(tuning);
    tuning.api_version = AP_PIPELINE_CONTROL_API_VERSION;
    tuning.mask = AP_TUNING_AEC_MU | AP_TUNING_AGC_TARGET;
    tuning.aec_mu = 0.33f;
    tuning.agc_target_dbfs = -17.0f;
    assert(ap_pipeline_apply_tuning(pipeline, &tuning) == AP_OK);
    assert(ap_pipeline_get_tuning(pipeline, &applied) == AP_OK);
    assert(applied.aec_mu == 0.33f);
    assert(applied.agc_target_dbfs == -17.0f);
    assert(applied.ns_floor == config.ns_floor);
    assert(applied.limiter_dbfs == config.limiter_dbfs);
    assert(ap_pipeline_get_config(pipeline, &readback) == AP_OK);
    assert(readback.aec_mu == applied.aec_mu);
    assert(readback.agc_target_dbfs == applied.agc_target_dbfs);
    assert(readback.ns_floor == applied.ns_floor);
    assert(readback.limiter_dbfs == applied.limiter_dbfs);
    assert(ap_pipeline_apply_tuning(pipeline, &applied) == AP_OK);
}

static void test_stale_render_excludes_erle(void) {
    ap_config_t cfg = ap_config_default(AP_PROFILE_CALL);
    int16_t render[AP_MAX_IO_FRAME_SAMPLES], mic[AP_MAX_IO_FRAME_SAMPLES];
    int16_t out[AP_MAX_IO_FRAME_SAMPLES];
    ap_metrics_t before, after;
    if (!(cfg.stages & AP_STAGE_AEC)) return;
    cfg.stages &= ~AP_STAGE_BF;
    cfg.mic_channels = 1;
    cfg.initial_delay_ms = 0;
    cfg.enable_delay_tracking = cfg.enable_clock_drift_compensation = 0;
    ap_pipeline_t *p = new_pipeline(&cfg);
    const size_t n = ap_pipeline_frame_samples(p);
    for (size_t i = 0; i < n; ++i) {
        render[i] = (int16_t)(12000 * sin(0.18 * i));
        mic[i] = (int16_t)(700 * sin(0.09 * i));
    }
    for (int frame = 0; frame < 12; ++frame) {
        if (frame < 6 || frame == 11)
            assert(ap_pipeline_push_render(p, render, n) == AP_OK);
        ap_pipeline_get_metrics(p, &before);
        assert(ap_pipeline_process_capture(p, mic, n, out) == AP_OK);
        ap_pipeline_get_metrics(p, &after);
        if (frame >= 7 && frame < 11) {
            assert(after.render_underruns == before.render_underruns + 1);
            assert(!after.erle_valid);
            assert(after.aec_convergence_frames == before.aec_convergence_frames);
        }
        if (frame == 5 || frame == 11) assert(after.erle_valid);
    }
}

int main(void) {
    test_stale_render_excludes_erle();
    test_query_and_discontinuity_validation();
    test_tuning_validation();
    test_tuning_survives_processing();
    test_readback_round_trip();
    puts("audio-pipeline v2 pipeline control contracts: OK");
    return 0;
}

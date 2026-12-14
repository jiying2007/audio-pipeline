/* Host transport probe. Accepted PCM is not a hardware presentation event. */
#define _GNU_SOURCE
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "audio_pipeline/audio_runtime.h"
#ifdef NDEBUG
#error Assertions required
#endif

enum { N = 160, FRAMES = 100 };
static int16_t source[N * FRAMES], accepted[N];
static FILE *stimulus(const char *path, const char *mode) {
    assert(!strcmp(path, "stimulus") && !strcmp(mode, "rb"));
    return fmemopen(source, sizeof(source), mode);
}

static ap_status_t observe(ap_runtime_t *, const int16_t *, const int16_t *,
                           const ap_frame_metadata_t *);
#define main duplex_main
#define fopen stimulus
#define ap_runtime_submit_frame observe
#include "../../../examples/alsa_runtime_duplex.c"
#undef ap_runtime_submit_frame
#undef fopen
#undef main

struct snd_pcm { int stream; };
static snd_pcm_t devices[3];
static enum { NORMAL, GAP, RETRY, FAIL_READ } scenario;
static unsigned writes, offset, submitted, resets, silent, metadata_count, lost;
static unsigned accepted_samples, timestamps;

int snd_pcm_open(snd_pcm_t **p, const char *name, int stream, int flags) {
    (void)name;
    assert(!flags && (stream == SND_PCM_STREAM_CAPTURE || stream == SND_PCM_STREAM_PLAYBACK));
    *p = &devices[stream];
    (*p)->stream = stream;
    return 0;
}
int snd_pcm_set_params(snd_pcm_t *p, int f, int a, unsigned ch, unsigned rate,
                       int resample, unsigned latency) {
    (void)p; (void)f; (void)a; (void)resample; (void)latency;
    assert(ch == 1 && rate == 16000);
    return 0;
}
int snd_pcm_close(snd_pcm_t *p) { (void)p; return 0; }
int snd_pcm_resume(snd_pcm_t *p) { (void)p; abort(); }
int snd_pcm_prepare(snd_pcm_t *p) { (void)p; abort(); }
int snd_pcm_drop(snd_pcm_t *p) { (void)p; abort(); }
const char *snd_strerror(int err) { return strerror(-err); }
int snd_pcm_recover(snd_pcm_t *p, int err, int quiet) {
    (void)quiet;
    if (p->stream == SND_PCM_STREAM_CAPTURE) {
        assert(scenario == FAIL_READ && err == -EIO);
        return err;
    }
    assert(scenario == RETRY && err == -EPIPE && offset == 64 && !resets);
    ++resets;
    offset = 0;
    return 0;
}
snd_pcm_sframes_t snd_pcm_writei(snd_pcm_t *p, const void *buf, snd_pcm_uframes_t n) {
    assert(p->stream == SND_PCM_STREAM_PLAYBACK && writes == submitted);
    assert(writes < FRAMES && n == N - offset);
    if (scenario == RETRY && writes == 40 && !resets) {
        if (offset) return -EPIPE;
        n = 64;
    }
    const int gap = scenario == GAP && writes >= 40 && writes % 40 < 3;
    for (unsigned i = 0; i < n; ++i) {
        int16_t value = ((const int16_t *)buf)[i];
        assert(value == (gap ? 0 : source[writes * N + offset + i]));
        accepted[offset + i] = value;
    }
    accepted_samples += n;
    offset += n;
    if (offset == N) {
        silent += gap;
        ++writes;
        offset = 0;
    }
    return n;
}
snd_pcm_sframes_t snd_pcm_readi(snd_pcm_t *p, void *buf, snd_pcm_uframes_t n) {
    assert(p->stream == SND_PCM_STREAM_CAPTURE && writes == submitted + 1 && n == N);
    if (scenario == FAIL_READ && submitted == 40) return -EIO;
    memset(buf, 0, N * sizeof(int16_t));
    return n;
}
static ap_status_t observe(ap_runtime_t *rt, const int16_t *mic, const int16_t *ref,
                           const ap_frame_metadata_t *m) {
    assert(writes == submitted + 1 && ref && !memcmp(ref, accepted, sizeof(accepted)));
    if (m) {
        ++metadata_count;
        assert(m->stream_sequence == submitted);
        timestamps += !!(m->flags & (AP_FRAME_CAPTURE_TIMESTAMP_VALID |
                                     AP_FRAME_RENDER_TIMESTAMP_VALID));
        lost += m->lost_render_frames;
        if (scenario == GAP) {
            assert((submitted == 40 || submitted == 80) && m->lost_render_frames == 3);
            assert(m->flags == AP_FRAME_RENDER_DISCONTINUITY);
        } else {
            assert(scenario == RETRY && submitted == 40 && !m->lost_render_frames);
            assert(m->flags == (AP_FRAME_RENDER_DISCONTINUITY | AP_FRAME_XRUN));
        }
    }
    assert(ap_runtime_submit_frame(rt, mic, ref, m) == AP_OK);
    ++submitted;
    /* Serialize to avoid host scheduling as a second variable. */
    ap_runtime_metrics_t metrics = {.struct_size = sizeof(metrics),
                                    .api_version = AP_RUNTIME_API_VERSION};
    for (unsigned i = 0; i < 20000; ++i) {
        assert(ap_runtime_read_metrics(rt, &metrics) == AP_OK);
        if (metrics.processed_frames == submitted) {
            assert(!metrics.timestamp_frames && !metrics.failed_frames);
            return AP_OK;
        }
        nap_100us();
    }
    abort();
}
int main(int argc, char **argv) {
    assert(argc == 2 && strlen(argv[1]) == 1 && strchr("0123", argv[1][0]));
    scenario = argv[1][0] - '0';
    for (unsigned i = 0; i < N * FRAMES; ++i) source[i] = (int16_t)(i + 1);
    if (scenario == GAP) {
        assert(!setenv("AP_FAULT_RENDER_GAP_EVERY", "40", 1));
        assert(!setenv("AP_FAULT_RENDER_GAP_FRAMES", "3", 1));
    }
    char *args[] = {"probe", "capture", "playback", "stimulus", "-", "1", "-1",
                    "16000", "1", NULL};
    int rc = duplex_main(9, args);
    assert(rc == (scenario == FAIL_READ));
    assert(submitted == (scenario == FAIL_READ ? 40u : 100u));
    assert(writes == submitted + (scenario == FAIL_READ));
    assert(!timestamps && !offset && resets == (scenario == RETRY));
    assert(accepted_samples == writes * N + resets * 64);
    assert(metadata_count == (scenario == GAP ? 2u : resets));
    assert(silent == (scenario == GAP ? 6u : 0u) && lost == silent);
    printf("{\"case\":%d,\"exit\":%d,\"accepted_samples\":%u,\"complete_writes\":%u,"
           "\"silent\":%u,\"submitted\":%u,\"metadata\":%u,\"declared_lost\":%u,"
           "\"timestamps\":%u,\"reset_prefix\":%u,\"unpaired_frames\":%u}\n",
           scenario, rc, accepted_samples, writes, silent, submitted, metadata_count,
           lost, timestamps, resets * 64, writes - submitted);
    return 0;
}

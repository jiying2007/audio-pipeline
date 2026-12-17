/* Scripted PCM queues, real synchronous example and pipeline. No device I/O. */
#define _GNU_SOURCE
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "audio_pipeline/audio_pipeline.h"
static FILE *open_buffer(const char *, const char *);
static ap_status_t note(ap_pipeline_t *, ap_discontinuity_flags_t, uint32_t);
static ap_status_t push(ap_pipeline_t *, const int16_t *, size_t);
static ap_status_t process(ap_pipeline_t *, const int16_t *, size_t, int16_t *);
#define main duplex_main
#define fopen open_buffer
#define ap_pipeline_notify_stream_discontinuity note
#define ap_pipeline_push_render push
#define ap_pipeline_process_capture process
#include "../examples/alsa_duplex.c"
#undef ap_pipeline_process_capture
#undef ap_pipeline_push_render
#undef ap_pipeline_notify_stream_discontinuity
#undef fopen
#undef main

enum fault { CLEAN, PIPE, PREPARE, RESUME, INTERRUPT, FAILURE };
static enum fault fault;
struct snd_pcm { int stream; unsigned calls; };
static snd_pcm_t devices[3];
static int direction;
static int16_t farend[FRAME], queued[FRAME], captured[FRAME * MIC_CHANNELS];
static unsigned count, flags, pushes, processed, resumed;
static FILE *open_buffer(const char *path, const char *mode) {
    if (!strcmp(path, "far")) return fmemopen(farend, sizeof(farend), mode);
    assert(!strcmp(path, "out"));
    return fmemopen(NULL, sizeof(farend) + 1, mode);
}
int snd_pcm_open(snd_pcm_t **p, const char *name, int stream, int options) {
    (void)name; (void)options;
    *p = &devices[stream];
    **p = (snd_pcm_t){stream, 0};
    return 0;
}
int snd_pcm_set_params(snd_pcm_t *p, int f, int a, unsigned ch, unsigned rate,
                       int resample, unsigned latency) {
    (void)f; (void)a; (void)resample; (void)latency;
    assert(rate == RATE && ch == (p->stream == SND_PCM_STREAM_CAPTURE ? MIC_CHANNELS : 1));
    return 0;
}
int snd_pcm_close(snd_pcm_t *p) { (void)p; return 0; }
const char *snd_strerror(int e) { return strerror(-e); }
int snd_pcm_resume(snd_pcm_t *p) {
    assert(p->stream == direction);
    ++resumed;
    return fault == RESUME ? 0 : -ENOSYS;
}
int snd_pcm_prepare(snd_pcm_t *p) {
    if (p->stream == SND_PCM_STREAM_PLAYBACK) count = 0;
    return 0;
}
int snd_pcm_recover(snd_pcm_t *p, int err, int silent) {
    (void)silent;
    if (err == -EINTR) return 0;
    if (err == -ESTRPIPE && snd_pcm_resume(p) == 0) return 0;
    if (err == -EPIPE || err == -ESTRPIPE) return snd_pcm_prepare(p);
    return err;
}
static long transfer(snd_pcm_t *p, unsigned long n) {
    if (p->stream != direction || fault == CLEAN) return (long)n;
    switch (p->calls++) {
    case 0: return 64;
    case 1:
        if (fault == PIPE) return -EPIPE;
        if (fault == INTERRUPT) return -EINTR;
        if (fault == FAILURE) return -EIO;
        return -ESTRPIPE;
    default: return (long)n;
    }
}
long snd_pcm_writei(snd_pcm_t *p, const void *buf, unsigned long n) {
    long got = transfer(p, n);
    if (got > 0) {
        assert(count + got <= FRAME);
        memcpy(queued + count, buf, (size_t)got * sizeof(*queued));
        count += (unsigned)got;
    }
    return got;
}
long snd_pcm_readi(snd_pcm_t *p, void *buf, unsigned long n) {
    long got = transfer(p, n);
    for (long i = 0; i < got * MIC_CHANNELS; ++i)
        ((int16_t *)buf)[i] = (int16_t)((p->calls == 1 ? 100 : 200) + i % MIC_CHANNELS);
    return got;
}
static ap_status_t note(ap_pipeline_t *p, ap_discontinuity_flags_t f, uint32_t loss) {
    assert(!flags && !pushes && !loss && f);
    flags = f;
    return ap_pipeline_notify_stream_discontinuity(p, f, loss);
}
static ap_status_t push(ap_pipeline_t *p, const int16_t *buf, size_t n) {
    assert(n == FRAME && !memcmp(buf, farend, sizeof(farend)));
    ++pushes;
    return ap_pipeline_push_render(p, buf, n);
}
static ap_status_t process(ap_pipeline_t *p, const int16_t *buf, size_t n, int16_t *out) {
    assert(n == FRAME && pushes == 1);
    memcpy(captured, buf, sizeof(captured));
    ++processed;
    return ap_pipeline_process_capture(p, buf, n, out);
}

int main(void) {
    char *args[] = {"duplex", "cap", "play", "far", "out", NULL};
    unsigned failures = 0;
    for (unsigned i = 0; i < FRAME; ++i) farend[i] = (int16_t)(i + 1);
    for (direction = SND_PCM_STREAM_CAPTURE; direction <= SND_PCM_STREAM_PLAYBACK; ++direction) {
        for (fault = CLEAN; fault <= FAILURE; ++fault) {
            count = flags = pushes = processed = resumed = 0;
            int rc = duplex_main(5, args);
            if (fault == FAILURE) {
                assert(rc == 1 && !pushes && !processed);
                continue;
            }
            assert(!rc && pushes == 1 && processed == 1);
            assert(resumed == (unsigned)(fault == RESUME || fault == PREPARE));
            int reset = fault == PIPE || fault == PREPARE;
            int capture = direction == SND_PCM_STREAM_CAPTURE;
            unsigned expected = reset ? AP_DISCONTINUITY_XRUN |
                (capture ? AP_DISCONTINUITY_CAPTURE_GAP : AP_DISCONTINUITY_RENDER_GAP) : 0;
            unsigned wrong = 0;
            for (unsigned i = 0; i < FRAME * MIC_CHANNELS; ++i) {
                int prefix = capture && !reset && fault != CLEAN && i < 64 * MIC_CHANNELS;
                wrong += captured[i] != (int16_t)((prefix ? 100 : 200) + i % MIC_CHANNELS);
            }
            if (count != FRAME || memcmp(queued, farend, sizeof(queued)) ||
                wrong || flags != expected) {
                printf("stream=%d fault=%d queued=%u wrong_channels_samples=%u flags=%u expected=%u\n",
                       direction, fault, count, wrong, flags, expected);
                ++failures;
            }
        }
    }
    printf("failed=%u/12\n", failures);
    return failures != 0;
}

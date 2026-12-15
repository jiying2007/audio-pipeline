#ifndef ACOUSTIC_STREAM_H
#define ACOUSTIC_STREAM_H
#include "acoustic_guard.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct acoustic_stream acoustic_stream;

acoustic_stream *acoustic_stream_create(void);
void acoustic_stream_destroy(acoustic_stream *s);
int acoustic_stream_reset(acoustic_stream *s);
size_t acoustic_stream_bytes(void);

/* Two planar PCM16 channels. Output must be disjoint. Input length is
 * 256 frames at 16 kHz. Flush with two silent hops and reset on gaps.
 * No playback: render and residual must both be NULL.
 * With playback: supply render AND external echo residual (interleaved
 * L,R doubles, PCM amplitude, aligned to raw input without extra delay).
 * Returns -1 before updating state on invalid arguments. */
int acoustic_stream_process(acoustic_stream *s, const int16_t *left,
    const int16_t *right, const int16_t *render, const double *residual,
    size_t frames, int16_t *out);
#ifdef __cplusplus
}
#endif
#endif

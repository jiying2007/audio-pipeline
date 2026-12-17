#ifndef ACOUSTIC_ENHANCER_H
#define ACOUSTIC_ENHANCER_H
#include "acoustic_echo.h"
#ifdef __cplusplus
extern "C" {
#endif

/* End-to-end 16 kHz echo cancellation, spectral filtering and speech guard.
 * One instance per stream. Output latency is two hops (512 samples). */
typedef struct acoustic_enhancer acoustic_enhancer;
acoustic_enhancer *enhancer_create(echo_mode mode);
void enhancer_destroy(acoustic_enhancer *s);
int enhancer_reset(acoustic_enhancer *s);
/* Worst case across modes, or per-mode total excluding allocator overhead. */
size_t enhancer_state_bytes(void);
size_t enhancer_mode_bytes(echo_mode mode);
int enhancer_get_stats(const acoustic_enhancer *s, echo_stats *stats);

/* Validity is explicit on this entry. Invalid render advances one hop as
 * missing; capture discontinuities still require enhancer_reset(). */
int enhancer_process_valid(acoustic_enhancer *s, const int16_t *left, const int16_t *right,
                           const int16_t *render, int valid, size_t frames, int16_t *mono);
#ifdef ACOUSTIC_ACTIVITY
/* Last output hop. Returns -1 before the first hop or after reset. */
int enhancer_activity(const acoustic_enhancer *s, float *probability, int *active);
#endif

/* 256 planar PCM16 samples per channel, synchronized. For a missing render
 * hop pass zeros, not NULL. Flush with two all-zero hops, then reset.
 * Return -1 for invalid arguments without advancing the state. */
int enhancer_process(acoustic_enhancer *s, const int16_t *left, const int16_t *right,
                     const int16_t *render, size_t frames, int16_t *mono);
#ifdef __cplusplus
}
#endif
#endif

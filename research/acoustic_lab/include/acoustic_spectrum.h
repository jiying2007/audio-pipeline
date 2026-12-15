#ifndef ACOUSTIC_SPECTRUM_H
#define ACOUSTIC_SPECTRUM_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

enum { SPECTRUM_HOP = 256, SPECTRUM_RATE = 16000 };
typedef struct acoustic_spectrum acoustic_spectrum;

/* One stream, one hop delay. Input is interleaved L,R in PCM16 units,
 * optionally after echo cancellation. Output must be disjoint.
 * Allocate outside callbacks. Flush with one zero hop and reset on gaps. */
acoustic_spectrum *spectrum_create(void);
void spectrum_destroy(acoustic_spectrum *s);
int spectrum_reset(acoustic_spectrum *s);
size_t spectrum_state_bytes(void);
int spectrum_process(acoustic_spectrum *s, const double *pair, size_t frames, int16_t *mono);
#ifdef __cplusplus
}
#endif
#endif

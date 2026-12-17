/* Research postfilter. Link one of the two configurations per executable. */
#ifndef ACOUSTIC_GUARD_H
#define ACOUSTIC_GUARD_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

enum { ACOUSTIC_HOP = 256, ACOUSTIC_RATE = 16000 };
typedef struct acoustic_guard acoustic_guard;

/* One instance per stream. Create/destroy outside the audio callback. */
acoustic_guard *acoustic_create(void);
void acoustic_destroy(acoustic_guard *stream);
int acoustic_reset(acoustic_guard *stream);
size_t acoustic_state_bytes(void);
int acoustic_spatial_enabled(void);

/* All channels are synchronous planar int16. Mono already has 256 samples
 * of front-end delay. Output must be separate from every input. Supply
 * raw left/right in spatial mode, NULL/NULL in baseline mode. Returns -1 on invalid input
 * without advancing the stream. First output hop after reset is silent. */
int acoustic_process(acoustic_guard *stream, const int16_t *mono, const int16_t *render,
                const int16_t *left, const int16_t *right, int16_t *output,
                size_t samples);
#ifdef __cplusplus
}
#endif
#endif

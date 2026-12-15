/* Research postfilter. Link one of the two configurations per executable. */
#ifndef F10_GUARD_H
#define F10_GUARD_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

enum { F10_HOP = 256, F10_RATE = 16000 };
typedef struct f10_guard f10_guard;

/* One instance per stream. Create/destroy outside the audio callback. */
f10_guard *f10_create(void);
void f10_destroy(f10_guard *stream);
int f10_reset(f10_guard *stream);
size_t f10_state_bytes(void);
int f10_spatial_enabled(void);

/* All channels are synchronous planar int16. Mono already has 256 samples
 * of front-end delay. Output must be separate from every input. Supply
 * raw left/right for 537, NULL/NULL for 529. Returns -1 on invalid input
 * without advancing the stream. First output hop after reset is silent. */
int f10_process(f10_guard *stream, const int16_t *mono, const int16_t *render,
                const int16_t *left, const int16_t *right, int16_t *output,
                size_t samples);
#ifdef __cplusplus
}
#endif
#endif

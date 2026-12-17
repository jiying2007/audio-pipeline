#ifndef ACOUSTIC_ECHO_H
#define ACOUSTIC_ECHO_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

enum { ECHO_HOP = 256 };
typedef struct acoustic_echo acoustic_echo;
/* Partitioned research mode counts updated/frozen hops in the FIR counters. */
typedef enum { ECHO_SPARSE, ECHO_CORRECTED, ECHO_PARTITIONED } echo_mode;
typedef struct {
    uint64_t sparse_updates, fir_accepted, fir_rejected;
} echo_stats;

/* Allocate outside the callback. Use one instance per synchronized stream.
 * Supply zeros during render gaps. Reset on capture discontinuities. */
acoustic_echo *echo_create(echo_mode mode);
void echo_destroy(acoustic_echo *s);
int echo_reset(acoustic_echo *s);
/* Worst-case allocation, or exact requested bytes for one mode (0 if invalid). */
size_t echo_state_bytes(void);
size_t echo_mode_bytes(echo_mode mode);
int echo_get_stats(const acoustic_echo *s, echo_stats *stats);

/* Planar signed PCM16 in, interleaved double L,R in PCM units out.
 * Output must be disjoint. No additional hop delay. */
int echo_process(acoustic_echo *s, const int16_t *left, const int16_t *right,
                 const int16_t *render, size_t frames, double *residual);
#ifdef __cplusplus
}
#endif
#endif

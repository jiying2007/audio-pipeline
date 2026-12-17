#ifndef F10_SPATIAL_H
#define F10_SPATIAL_H

#include "dsp/ap_dsp.h"

#ifdef F10_PACKED_POWER
#include <float.h>
#include <string.h>
_Static_assert(sizeof(float) == 4 && FLT_RADIX == 2 && FLT_MANT_DIG == 24 &&
               FLT_MAX_EXP == 128 && FLT_MIN_EXP == -125, "binary32 required");
typedef struct { uint8_t bytes[3]; } f10_power_t;
_Static_assert(sizeof(f10_power_t) == 3, "unexpected padding");

/* Internal input is finite power, optionally relative to a fixed calibration. */
static inline f10_power_t pack_power(float power) {
    uint32_t bits;
    memcpy(&bits, &power, sizeof(bits));
#ifdef F10_CENTER_POWER
    const uint32_t sign = (bits >> 8) & 0x800000u;
    bits &= 0x7fffffffu;
    uint32_t code = (bits + 127u + ((bits >> 8) & 1u)) >> 8;
    if (code >= 0x7f8000u) code = 0x7f7fffu;
    code |= sign;
#else
    bits &= 0x7fffffffu;
    uint32_t code = (bits + 63u + ((bits >> 7) & 1u)) >> 7;
    if (code >= 0xff0000u) code = 0xfeffffu;
#endif
    return (f10_power_t){{(uint8_t)code, (uint8_t)(code >> 8), (uint8_t)(code >> 16)}};
}

static inline float unpack_power(f10_power_t p) {
    uint32_t bits = ((uint32_t)p.bytes[0] << 7) | ((uint32_t)p.bytes[1] << 15) |
                    ((uint32_t)p.bytes[2] << 23);
#ifdef F10_CENTER_POWER
    bits <<= 1;
#endif
    float value;
    memcpy(&value, &bits, sizeof(value));
    return value;
}
#else
typedef float f10_power_t;
static inline float pack_power(float x) { return x; }
static inline float unpack_power(float x) { return x; }
#endif

#ifdef F10_WIDE_FORWARD
typedef struct { double re, im; } f10_complex64_t;
#endif
/* Research only. One instance per stream. Samples are in PCM16 units. */
typedef struct {
    f10_power_t history[130][101];
    float scratch[101], quiet[130];
    double sum[48];
    float previous[320], tail[160];
#ifdef F10_QUARTER_TABLE
    double quadrant[161];
#else
    float window[320];
#endif
    ap_complex_t data[320];
    union {
        ap_complex_t work[320];
#ifdef F10_WIDE_FORWARD
        f10_complex64_t forward[320];
#endif
    };
#ifndef F10_QUARTER_TABLE
    ap_complex_t twiddle[320];
#ifdef F10_WIDE_FORWARD
    double analysis_window[320];
    f10_complex64_t roots[320];
#endif
#endif
    unsigned pos, count;
} f10_spatial_t;

int f10_spatial_init(f10_spatial_t *s, const float quiet[161]);
/* Hop and output must be separate buffers. Send a final zero hop to drain. */
int f10_spatial_process(f10_spatial_t *s, const float hop[320], int active, float output[160]);

#endif

#ifndef F10_SINGLE_H
#define F10_SINGLE_H
#include "dsp/ap_dsp.h"
#include <math.h>

/* Same real input and zero padding as the 512-point forward transform. */
static inline ap_complex_t single_bin(const float *past, const float *now,
                                      const float *window, int bin) {
    const double angle = -6.283185307179586 * bin / 512;
    const double c = cos(angle), s = sin(angle);
    double x = 1, y = 0, re = 0, im = 0;
    for (int j = 0; j < 320; ++j) {
        const float sample = j < 160 ? past[j]*window[j] : now[j-160]*window[319-j];
        re += sample*x;
        im += sample*y;
        const double next = x*c-y*s;
        y = x*s+y*c;
        x = next;
    }
    return (ap_complex_t){(float)re, (float)im};
}
#endif

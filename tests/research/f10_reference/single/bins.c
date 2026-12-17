#include "single.h"
#include "enhance/ap_window.h"
#include <stdio.h>

int main(void) {
    const float *w = ap_window_half(160);
    unsigned seed = 1212;
    for (int test = 0; test < 4; ++test) {
        double peak = 0;
        for (int k = 4; k <= 107; ++k) {
            float data[320] = {0};
            ap_complex_t z[512] = {{0}};
            double norm = 0;
            for (int i = 0; i < 320; ++i) {
                if (test == 1) data[i] = i == 319;
                if (test == 2) {
                    seed = 1664525u*seed+1013904223u;
                    data[i] = (float)(seed >> 8)/8388608.0f-1;
                }
                if (test == 3) data[i] = (float)sin(6.283185307179586*k*i/512);
                z[i].re = data[i]*w[i < 160 ? i : 319-i];
                norm += fabs(z[i].re);
            }
            ap_fft(z, 512, 0);
            const ap_complex_t b = single_bin(data, data+160, w, k);
            const double error = hypot((double)b.re-z[k].re, (double)b.im-z[k].im)/fmax(1, norm);
            if (!isfinite(error) || error > 1e-5) return 1;
            if (error > peak) peak = error;
        }
        printf("%.17g\n", peak);
    }
    return 0;
}

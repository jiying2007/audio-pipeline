#include "acoustic_spectrum.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d\n", __LINE__); return 1; } } while (0)

int main(void) {
    enum { H = SPECTRUM_HOP };
    double pair[2*H] = {0};
    int16_t a[H], b[H], zero[H] = {0};
    acoustic_spectrum *s = spectrum_create(), *other = spectrum_create();
    CHECK(s && other && spectrum_state_bytes() <= 32768);
    CHECK(spectrum_reset(NULL) == -1);
    CHECK(spectrum_process(s, pair, H-1, a) == -1);
    CHECK(spectrum_process(s, pair, H, (int16_t *)pair) == -1);
    pair[2*H-1] = NAN;
    CHECK(spectrum_process(s, pair, H, a) == -1);
    for (int i=0; i<2*H; ++i) pair[i] = 1500;
    CHECK(!spectrum_process(s, pair, H, a) && !memcmp(a, zero, sizeof(a)));
    CHECK(!spectrum_process(s, pair, H, a));
    for (int i=0; i<H; ++i) CHECK(a[i] == 1500);
    CHECK(!spectrum_reset(s));
    for (int j=0; j<50; ++j) {
        for (int i=0; i<2*H; ++i) pair[i] = (i*51+j*87)%2113-1024;
        CHECK(!spectrum_process(s, pair, H, a));
        CHECK(!spectrum_process(other, pair, H, b));
        CHECK(!memcmp(a,b,sizeof(a)));
    }
#ifdef TEST_BAND_TRACK
    /* Coherent harmonics with an independent interference floor. */
    CHECK(!spectrum_reset(s));
    unsigned seed=219;
    double cross=0, power=0;
    for (int j=0; j<64; ++j) {
        for (int i=0;i<H;++i) {
            double phase=6.283185307179586*i/H;
            double target=900*sin(5*phase)+800*sin(12*phase);
            for (int ch=0;ch<2;++ch) {
                seed=1664525u*seed+1013904223u;
                pair[2*i+ch]=target+(int)(seed>>21)-1024;
            }
        }
        CHECK(!spectrum_process(s,pair,H,a));
        if (!j) CHECK(!memcmp(a,zero,sizeof(a)));
        if (j>=32) for (int i=0;i<H;++i) {
            double phase=6.283185307179586*i/H;
            double target=900*sin(5*phase)+800*sin(12*phase);
            cross+=a[i]*target;
            power+=target*target;
        }
    }
    CHECK(cross>0.8*power);
#ifdef TEST_EARLY_BAND
    /* Two weaker common peaks on a diffuse floor. Using whole cycles
     * per hop aligns the target with the delayed output. */
    CHECK(!spectrum_reset(s));
    seed=1139;
    cross=power=0.;
    for (int j=0; j<96; ++j) {
        double target[H];
        for (int i=0; i<H; ++i) {
            double phase=6.283185307179586*i/H;
            target[i]=185*(sin(5*phase)+sin(12*phase));
            for (int ch=0; ch<2; ++ch) {
                seed=1664525u*seed+1013904223u;
                pair[2*i+ch]=target[i]+(int)(seed>>21)-1024;
            }
        }
        CHECK(!spectrum_process(s,pair,H,a));
        if (j>=32) for (int i=0; i<H; ++i) {
            cross+=a[i]*target[i];
            power+=target[i]*target[i];
        }
    }
    CHECK(cross>0.25*power);
#ifdef TEST_BAND_LIMIT
    /* Provisional peaks stay bounded, unlike the strict pair above. */
    CHECK(cross<0.4*power);
#endif
#endif
#endif
    spectrum_destroy(s);
    spectrum_destroy(other);
    return 0;
}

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
    spectrum_destroy(s);
    spectrum_destroy(other);
    return 0;
}

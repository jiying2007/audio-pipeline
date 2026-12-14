/* FE-F10-247. Private observer for the packed stereo spectrum before masking. */
#include <math.h>
#include <spatial.h>

typedef struct { double left, right, re, im; } band_cov;
typedef struct { band_cov band[4]; } balance_state;
_Static_assert(sizeof(balance_state) == 128, "state size");

void balance_step(balance_state *state, const ap_complex_t *data, double out[4]) {
    for (int j = 0; j < 4; ++j) {
        band_cov *s = &state->band[j];
        double left = 0, right = 0, re = 0, im = 0;
        for (int k = 20 + 12*j; k < 32 + 12*j; ++k) {
            const ap_complex_t a = data[k], b = data[320-k];
            const double xr = .5f*(a.re+b.re), xi = .5f*(a.im-b.im);
            const double yr = .5f*(a.im+b.im), yi = .5f*(b.re-a.re);
            left += xr*xr + xi*xi;
            right += yr*yr + yi*yi;
            re += xr*yr + xi*yi;
            im += xi*yr - xr*yi;
        }
        s->left = .9*s->left + .1*left;
        s->right = .9*s->right + .1*right;
        s->re = .9*s->re + .1*re;
        s->im = .9*s->im + .1*im;
        const double total = s->left + s->right;
        const double diff = s->left - s->right;
        const double gap = sqrt(diff*diff + 4*(s->re*s->re + s->im*s->im));
        const double low = fmax(0, .5*(total-gap));
        const double w = total > 0 ? fmin(s->left, s->right)/total : 0;
        out[j] = (1-w)*s->left + w*low;
    }
}

#ifdef BALANCE_PROBE
#include <stdio.h>
#include <spatial.c>

int main(void) {
    static f10_spatial_t dsp;
    const float quiet[161] = {0};
    float hop[320];
    balance_state state = {0};
    unsigned n = 0;
    for (;;) {
        size_t size = fread(hop, 1, sizeof(hop), stdin);
        if (!size && feof(stdin) && !ferror(stdin)) break;
        if (size != sizeof(hop)) return 2;
        for (int i = 0; i < 320; ++i)
            if (!isfinite(hop[i]) || fabsf(hop[i]) > 65536) return 3;
        if (!n) {
            state = (balance_state){0};
            if (f10_spatial_init(&dsp, quiet)) return 4;
        }
        double y[4];
        analyze64(&dsp, hop);
        balance_step(&state, dsp.data, y);
        memcpy(dsp.previous, hop, sizeof(hop));
        if (fwrite(y, sizeof(y), 1, stdout) != 1) return 5;
        n = (n+1)%330;
    }
    return n ? 2 : fflush(stdout) ? 5 : 0;
}
#endif

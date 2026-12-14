/* FE-F10-80. Private translation unit reuses the frozen 23q transform and estimator. */
#include "spatial.c"

typedef struct {
    f10_spatial_t dsp;
    double level[101], high[101], peak[101];
    signed char sign[101];
    double background, reference;
} follow_stream;

_Static_assert(sizeof(follow_stream) <= 65536, "stream budget");

int follow_init(follow_stream *f, const float *quiet, double mid, double high) {
    if (!f || !isfinite(mid) || !isfinite(high) || mid < 0 || high < 0) return -1;
    if (f10_spatial_init(&f->dsp, quiet)) return -1;
    f->background = mid;
    f->reference = high;
    return 0;
}

/* Bits 0 and 1 are the original W vote and the additional protection respectively. */
static int decision(follow_stream *f) {
    f10_spatial_t *s = &f->dsp;
    double mid = 0, high = 0, energy = 0, curve[5] = {0};
    for (int k = 20; k < 150; ++k) {
        const ap_complex_t a = s->data[k], b = s->data[320-k];
        const double xr = .5*((double)a.re+b.re), xi = .5*((double)a.im-b.im);
        const double p = xr*xr+xi*xi;
        if (k >= 68) {
            high += p;
            continue;
        }
        mid += p;
        const double yr = .5*((double)a.im+b.im), yi = .5*((double)b.re-a.re);
        energy += .5*(p+yr*yr+yi*yi);
        const double re = xr*yr+xi*yi, im = xi*yr-xr*yi;
        for (int d = -2; d <= 2; ++d) {
            const f10_complex64_t w = root64(s, (320+d*k)%320);
            curve[d+2] += w.re*re-w.im*im;
        }
    }
    int best = 0, ties = 0;
    for (int i = 1; i < 5; ++i) {
        if (curve[i] > curve[best]) { best = i; ties = 0; }
        else if (curve[i] == curve[best]) ties = 1;
    }
    const unsigned pos = s->pos, n = s->count < 101 ? s->count+1 : 101;
    f->level[pos] = mid;
    f->high[pos] = high;
    f->peak[pos] = curve[best]/fmax(energy, 1e-15);
    f->sign[pos] = (signed char)(ties || curve[best] <= 0 ? 0 : (best > 2)-(best < 2));
    double total = 0, levels = 0, upper = 0;
    int signs = 0;
    for (unsigned i = 0; i < n; ++i) {
        total += f->peak[i];
        signs += f->sign[i];
        levels += f->level[i];
        upper += f->high[i];
    }
    const double agreement = fabs((double)signs)*sqrt(fmax(0., total/n));
    if (fmax(total, agreement) >= n/sqrt(2.)) return 1;
    if (f->background > 0 && f->reference > 0 &&
        levels > 2*f->background*n*fmax(1., upper/(n*f->reference))) return 2;
    return 0;
}

int follow_step(follow_stream *f, const float *hop, int active, float *output) {
    if (!f || !hop || !output || (active != 0 && active != 1)) return -1;
    f10_spatial_t *s = &f->dsp;
    if (!active) return f10_spatial_process(s, hop, 0, output);
    for (int i = 0; i < 320; ++i)
        if (!isfinite(hop[i]) || fabsf(hop[i]) > 65536) return -1;
    analyze64(s, hop);
    const int mask = decision(f);
    process_bins(s);
    if (mask) {
        for (int k = 20; k < 68; ++k)
            s->data[k] = s->data[320-k] = (ap_complex_t){0, 0};
    }
    transform(s, 1);
    for (int i = 0; i < 160; ++i) {
        output[i] = s->previous[2*i]+s->tail[i]+s->data[i].re*synthesis_window(s,i);
        s->tail[i] = s->data[i+160].re*synthesis_window(s,i+160);
    }
    memcpy(s->previous, hop, sizeof(s->previous));
    return mask;
}

#ifdef F10_SIZE
follow_stream measured_stream;
f10_spatial_t measured_base;
#endif

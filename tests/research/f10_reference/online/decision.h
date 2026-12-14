/* FE-F10-457. Include after the packed 320-point analysis implementation. */
#ifndef F10_ONLINE_DECISION_H
#define F10_ONLINE_DECISION_H

/* Frozen FE-F10-452 model. These are model parameters, not audio. */
static const double weights[33] = {
    -4.537543419008471,
    4.678159134638809,
    -6.191949113788062,
    3.561203725152804,
    0.017461779582009864,
    -0.8966974968949939,
    -1.6459329412688002,
    -0.41429553133497105,
    -0.18944728775816247,
    -0.29455550886514875,
    -2.7101052488088455,
    -0.40625327626847174,
    3.4143869391659756,
    -4.473590240664875,
    -5.639271798351126,
    -3.3016023118680176,
    2.5300257722473902,
    -2.423204970963309,
    -0.7107649263286159,
    1.4182710090077113,
    0.14418658478456314,
    0.9479210336417452,
    -2.0585454234607545,
    -0.4454088536751652,
    -0.3943834987345922,
    0.9968000052949043,
    -1.5326327690583006,
    2.2156786551540915,
    -1.1417403244670028,
    2.3088165641590215,
    -0.3261461215199152,
    0.7141818121920742,
    4.519475145733495,
};

typedef struct {
    float spectra[10][48][4]; /* two auto powers, real and imaginary cross power */
    float upper[10][2];
    double history[100][2], delayed[5];
    unsigned slot, count, pos, lag, filled, warm, request;
} online_state;

static void online_observe(online_state *o, const f10_spatial_t *s)
{
    const unsigned t = o->slot;
    double high[2] = {0};
    for (int k = 20; k < 150; ++k) {
        const ap_complex_t a = s->data[k], b = s->data[320-k];
        const double xr = .5*((double)a.re+b.re), xi = .5*((double)a.im-b.im);
        const double yr = .5*((double)a.im+b.im), yi = .5*((double)b.re-a.re);
        const double px = xr*xr+xi*xi, py = yr*yr+yi*yi;
        if (k < 68) {
            float *p = o->spectra[t][k-20];
            p[0] = (float)px;
            p[1] = (float)py;
            p[2] = (float)(xr*yr+xi*yi);
            p[3] = (float)(xi*yr-xr*yi);
        } else {
            high[0] += px;
            high[1] += py;
        }
    }
    for (int ch = 0; ch < 2; ++ch) o->upper[t][ch] = (float)(high[ch]/82.);
    o->slot = (t+1)%10;
    /* Frame zero enters spectral history but has no decision or mean update. */
    if (!o->warm) {
        o->warm = 1;
        return;
    }

    double ref[2] = {0}, projection[2] = {0};
    for (int t0 = 0; t0 < 10; ++t0)
        for (int ch = 0; ch < 2; ++ch) ref[ch] += o->upper[t0][ch];
    for (int g = 0; g < 4; ++g) {
        double power_sum[2] = {0}, coherence[12], mean = 0., variance = 0.;
        for (int j = 0; j < 12; ++j) {
            double acc[4] = {0};
            for (int age = 0; age < 10; ++age)
                for (int q = 0; q < 4; ++q) acc[q] += o->spectra[age][12*g+j][q];
            power_sum[0] += acc[0];
            power_sum[1] += acc[1];
            coherence[j] = sqrt((acc[2]*acc[2]+acc[3]*acc[3]) /
                                ((acc[0]+1e-12)*(acc[1]+1e-12)));
            mean += coherence[j]/12.;
        }
        for (int j = 0; j < 12; ++j) {
            const double d = coherence[j]-mean;
            variance += d*d/12.;
        }
        const double features[4] = {
            log((power_sum[0]/12.+1e-12)/(ref[0]+1e-12)),
            log((power_sum[1]/12.+1e-12)/(ref[1]+1e-12)),
            mean, sqrt(variance)
        };
        for (int q = 0; q < 2; ++q)
            for (int j = 0; j < 4; ++j)
                projection[q] += weights[q*16+4*g+j]*features[j];
    }
    /* Centering commutes with each fixed linear projection. */
    double centered[2] = {0};
    for (int q = 0; q < 2; ++q) {
        double sum = 0.;
        for (unsigned j = 0; j < o->count; ++j) sum += o->history[j][q];
        if (o->count) centered[q] = projection[q]-sum/o->count;
        o->history[o->pos][q] = projection[q];
    }
    if (o->count < 100) ++o->count;
    o->pos = (o->pos+1)%100;
    const double score = centered[0]+(o->filled ? centered[1]-o->delayed[o->lag] : 0.);
    o->request = score > weights[32];
    o->delayed[o->lag] = centered[1];
    if (++o->lag == 5) {
        o->lag = 0;
        o->filled = 1;
    }
}
#endif

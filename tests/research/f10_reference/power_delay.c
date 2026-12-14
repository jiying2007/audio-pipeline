/* FE-F10-44. Preserve branch difference when the original ceiling binds. */
#include <float.h>
#include <math.h>
#include <stdio.h>

enum { FRAME = 160 };

static double energy(const float *x) {
    double sum = 0;
    for (unsigned j = 0; j < FRAME; ++j) sum += (double)x[j]*x[j];
    return sum;
}

/* At 100 Hz, even pi/2 phase would require only 40 samples. */
enum { HISTORY = 40 };
static double past[HISTORY];

static double delay_samples(const double *v) {
    const double pi = 3.141592653589793;
    double best = 0;
    unsigned peak = 1;
    for (unsigned k = 1; k < FRAME/2; ++k) {
        const double angle = 2*pi*k/FRAME;
        const double c = cos(angle), s = sin(angle);
        double x = 1, y = 0, a = 0, b = 0;
        for (unsigned j = 0; j < FRAME; ++j) {
            a += v[j]*x;
            b += v[j]*y;
            const double next = x*c-y*s;
            y = y*c+x*s;
            x = next;
        }
        const double power = a*a+b*b;
        /* Resolve numerical ties towards the lower frequency. */
        if (power > best*(1+1e-11)) {
            best = power;
            peak = k;
        }
    }
    const double angle = 2*pi*peak/FRAME;
    const double pole = exp(-2*pi*80/16000);
    return atan2((1-pole)*sin(angle), (1+pole)*(1-cos(angle)))/angle;
}

static int constrain(const float *base, float *peak) {
    const double limit = energy(base)*pow(10.0, 0.03);
    const double power = energy(peak);
    if (!isfinite(limit) || !isfinite(power)) return 3;
    if (power <= limit) {
        for (unsigned j = 0; j < HISTORY; ++j) past[j] = peak[FRAME-HISTORY+j];
        return 0;
    }

    const double drop = 1.0-limit/power;
    double vector[HISTORY+FRAME];
    for (unsigned j = 0; j < HISTORY; ++j) vector[j] = past[j];
    for (unsigned j = 0; j < FRAME; ++j) vector[HISTORY+j] = peak[j]-drop*base[j];
    for (unsigned j = 0; j < HISTORY; ++j) past[j] = vector[FRAME+j];
    const double delay = delay_samples(vector+HISTORY);
    if (!(delay >= 0 && delay < HISTORY)) return 4;
    const unsigned whole = (unsigned)delay;
    const double fraction = delay-whole;
    double norm = 0;
    for (unsigned j = FRAME; j > 0; --j) {
        const unsigned i = HISTORY+j-1;
        const double value = (1-fraction)*vector[i-whole]+fraction*vector[i-whole-1];
        vector[i] = value;
        norm += value*value;
    }
    const double gain = norm > 0 ? sqrt(limit/norm)*(1.0-2*FLT_EPSILON) : 0;
    for (unsigned j = 0; j < FRAME; ++j) {
        const double y = vector[HISTORY+j]*gain;
        if (!isfinite(y) || fabs(y) > FLT_MAX) return 4;
        peak[j] = (float)y;
    }
    return energy(peak) <= limit ? 0 : 4;
}

int main(void) {
    for (unsigned i = 0; i < 400; ++i) {
        float input[2][FRAME];
        if (fread(input, sizeof(input), 1, stdin) != 1) return 2;
        const int status = constrain(input[0], input[1]);
        if (status) return status;
        if (fwrite(input[1], sizeof(input[1]), 1, stdout) != 1) return 5;
    }
    return fgetc(stdin) == EOF && !ferror(stdin) && !fflush(stdout) ? 0 : 6;
}

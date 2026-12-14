/* FE-F10-39. Preserve branch difference when the original ceiling binds. */
#include <float.h>
#include <math.h>
#include <stdio.h>

enum { FRAME = 160 };

static double energy(const float *x) {
    double sum = 0;
    for (unsigned j = 0; j < FRAME; ++j) sum += (double)x[j]*x[j];
    return sum;
}

static int constrain(const float *base, float *peak) {
    const double limit = energy(base)*pow(10.0, 0.03);
    const double power = energy(peak);
    if (!isfinite(limit) || !isfinite(power)) return 3;
    if (power <= limit) return 0;

    const double drop = 1.0-limit/power;
    double norm = 0;
    for (unsigned j = 0; j < FRAME; ++j) {
        const double v = peak[j]-drop*base[j];
        norm += v*v;
    }
    /* power > limit >= energy(base), hence v cannot vanish. */
    const double gain = sqrt(limit/norm)*(1.0-2*FLT_EPSILON);
    for (unsigned j = 0; j < FRAME; ++j) {
        const double y = (peak[j]-drop*base[j])*gain;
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

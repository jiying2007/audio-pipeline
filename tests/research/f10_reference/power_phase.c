/* FE-F10-43. Preserve branch difference when the original ceiling binds. */
#include <float.h>
#include <math.h>
#include <stdio.h>

enum { FRAME = 160 };

static double energy(const float *x) {
    double sum = 0;
    for (unsigned j = 0; j < FRAME; ++j) sum += (double)x[j]*x[j];
    return sum;
}

/* Orthogonal 160-point real Fourier pairs. Only the completed current
 * frame is read. Leave DC and the unpaired Nyquist component untouched. */
static void compensate(double *v) {
    const double pi = 3.141592653589793;
    const double pole = exp(-2*pi*80/16000);
    double correction[FRAME] = {0};
    for (unsigned k = 1; k < FRAME/2; ++k) {
        const double angle = 2*pi*k/FRAME;
        const double c = cos(angle), s = sin(angle);
        /* H times the squared norm of its denominator. */
        const double real = (1+pole)*(1-c), imag = (1-pole)*s;
        const double mag = hypot(real, imag);
        double x = 1, y = 0, a = 0, b = 0;
        for (unsigned j = 0; j < FRAME; ++j) {
            a += v[j]*x;
            b += v[j]*y;
            const double next = x*c-y*s;
            y = y*c+x*s;
            x = next;
        }
        const double da = (2.0/FRAME)*((real/mag-1)*a-imag/mag*b);
        const double db = (2.0/FRAME)*((real/mag-1)*b+imag/mag*a);
        x = 1;
        y = 0;
        for (unsigned j = 0; j < FRAME; ++j) {
            correction[j] += da*x+db*y;
            const double next = x*c-y*s;
            y = y*c+x*s;
            x = next;
        }
    }
    for (unsigned j = 0; j < FRAME; ++j) v[j] += correction[j];
}

static int constrain(const float *base, float *peak) {
    const double limit = energy(base)*pow(10.0, 0.03);
    const double power = energy(peak);
    if (!isfinite(limit) || !isfinite(power)) return 3;
    if (power <= limit) return 0;

    const double drop = 1.0-limit/power;
    double vector[FRAME];
    double norm = 0;
    for (unsigned j = 0; j < FRAME; ++j) {
        const double v = peak[j]-drop*base[j];
        vector[j] = v;
        norm += v*v;
    }
    /* power > limit >= energy(base), hence v cannot vanish. */
    compensate(vector);
    const double gain = sqrt(limit/norm)*(1.0-2*FLT_EPSILON);
    for (unsigned j = 0; j < FRAME; ++j) {
        const double y = vector[j]*gain;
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

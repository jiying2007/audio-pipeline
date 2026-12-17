/* FE-F10-38. One synchronous pair of final NS frames at a time. */
#include <float.h>
#include <math.h>
#include <stdio.h>

enum { FRAME = 160 };

static double energy(const float *x) {
    double sum = 0;
    for (unsigned j = 0; j < FRAME; ++j) sum += (double)x[j]*x[j];
    return sum;
}

int main(void) {
    const double ratio = pow(10.0, 0.03);
    for (unsigned i = 0; i < 400; ++i) {
        float input[2][FRAME];
        if (fread(input, sizeof(input), 1, stdin) != 1) return 2;
        const double limit = energy(input[0])*ratio;
        const double power = energy(input[1]);
        if (!isfinite(limit) || !isfinite(power)) return 3;
        if (power > limit) {
            const double gain = sqrt(limit/power)*(1.0-2*FLT_EPSILON);
            for (unsigned j = 0; j < FRAME; ++j) input[1][j] = (float)(input[1][j]*gain);
            if (energy(input[1]) > limit) return 4;
        }
        if (fwrite(input[1], sizeof(input[1]), 1, stdout) != 1) return 5;
    }
    return fgetc(stdin) == EOF && !ferror(stdin) && !fflush(stdout) ? 0 : 6;
}

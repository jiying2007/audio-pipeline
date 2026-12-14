/* Test the C gain law before synthesis, independently of the speech corpus. */
#include <stdio.h>
#include <follow_stream.c>

static unsigned seed = 469;
static double sample(void) {
    seed = seed * 1664525u + 1013904223u;
    return (double)(seed >> 8) / 8388608. - 1.;
}

int main(void) {
    double worst = 0.;
    for (int t = 0; t < 1003; ++t) {
        double p[48], c[48], total = 0., cross = 0.;
        for (int k = 0; k < 48; ++k) {
            double x = t ? sample() : 0., y = t ? sample() : 0.;
            double u = t < 3 ? (t == 2 ? -x : x) : sample();
            double v = t < 3 ? (t == 2 ? -y : y) : sample();
            p[k] = x*x + y*y;
            double den = p[k] + u*u + v*v;
            c[k] = den ? 2.*(x*u + y*v)/den : 0.;
            total += p[k];
            cross += p[k]*c[k];
        }
        for (int j = 0; j <= 16; ++j) {
            double g = .5 + j/32., sum = 0.;
            for (int k = 0; k < 48; ++k) {
                double a = 1. + (float)balanced_delta(g, c[k], total ? cross/total : 0.);
                if (!(a >= 0. && a <= 1.) || (t < 3 && a != g)) return 1;
                sum += p[k]*a*a;
            }
            double error = fabs(sum-total*g*g)/fmax(total, 1.);
            if (!(error <= 1e-7)) return 2;
            worst = fmax(worst, error);
        }
    }
    printf("1003 spectra x 17 gains, worst %.9g\n", worst);
    return 0;
}

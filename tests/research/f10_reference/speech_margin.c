/* FE-F10-327 offline score margin oracle, native float64 rows. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

enum { DIM = 200, COUNT = 38656 };
static double bank[COUNT][DIM];

int main(void)
{
    double x[DIM];
    if (fread(bank, 1, sizeof bank, stdin) != sizeof bank)
        return 2;
    for (int i = 0; i < COUNT; ++i)
        for (int j = 0; j < DIM; ++j)
            if (!isfinite(bank[i][j]))
                return 3;
    for (;;) {
        size_t bytes = fread(x, 1, sizeof x, stdin);
        if (!bytes)
            return ferror(stdin) || fflush(stdout) ? 4 : 0;
        if (bytes != sizeof x)
            return 5;
        for (int j = 0; j < DIM; ++j)
            if (!isfinite(x[j]))
                return 6;
        double best = INFINITY;
        for (int i = 0; i < COUNT; ++i) {
            double worst = -INFINITY;
            for (int j = 0; j < DIM; ++j) {
                double delta = x[j] - bank[i][j];
                if (delta > worst)
                    worst = delta;
                if (worst >= best)
                    break;
            }
            if (worst < best)
                best = worst;
        }
        if (!isfinite(best) || fwrite(&best, sizeof best, 1, stdout) != 1)
            return 7;
    }
}

/* FE-F10-432. One delayed pulse stream. Model constant until reset. */
#include <math.h>
#include <stdint.h>

typedef struct {
    double history[5];
    uint8_t pos, full, high, pending;
} f10_short_offset;

_Static_assert(sizeof(f10_short_offset) <= 48, "short state budget");

void f10_short_reset(f10_short_offset *s) {
    if (s) *s = (f10_short_offset){0};
}

int f10_short_step(f10_short_offset *s, const double *x, const double *w, double cut) {
    if (!s || !x || !w || s->pos >= 5 || s->full > 1 || s->high > 1 ||
        s->pending > 1 || !isfinite(cut)) return -1;
    double level = 0., projection = 0.;
    for (int i = 0; i < 16; ++i) {
        level += x[i]*w[i];
        projection += x[i]*w[16+i];
    }
    if (s->full) level += projection - s->history[s->pos];
    if (!isfinite(level) || !isfinite(projection)) return -1;
    s->history[s->pos++] = projection;
    if (s->pos == 5) {
        s->pos = 0;
        s->full = 1;
    }
    int pulse = s->pending;
    int high = level > cut;
    s->pending = high && !s->high;
    s->high = (uint8_t)high;
    return pulse;
}

#ifdef F10_SHORT_PROBE
#include <stdio.h>

int main(void) {
    double x[16] = {1.}, w[33] = {0};
    f10_short_offset s = {0}, other = {0};
    w[16] = -1.;
    for (int j = 0; j < 5; ++j)
        if (f10_short_step(&s, x, w, 0.)) return 1;
    x[0] = 0.;
    if (f10_short_step(&s, x, w, 0.) || f10_short_step(&s, x, w, NAN) != -1 ||
        f10_short_step(&other, x, w, 0.) || f10_short_step(&s, x, w, 0.) != 1 ||
        f10_short_step(&s, x, w, 0.)) return 2;
    f10_short_reset(&s);
    if (s.full || s.pending || s.pos || s.high || fread(w, sizeof(w), 1, stdin) != 1) return 4;
    int code;
    while ((code = getchar()) != EOF) {
        if (!code) {
            f10_short_reset(&s);
            continue;
        }
        if (code != 1 || fread(x, sizeof(x), 1, stdin) != 1) return 5;
        int pulse = f10_short_step(&s, x, w, w[32]);
        if (pulse < 0 || putchar(pulse) == EOF) return 6;
    }
    return ferror(stdin) || fflush(stdout) ? 7 : 0;
}
#endif

/* FE-F10-428: one stream per state. Keep the model fixed until reset. */
#include <math.h>
#include <stdint.h>

enum { HISTORY = 80, DIM = 16 };
typedef struct {
    double past[HISTORY];
    uint8_t pos, full, high;
} f10_offset;

_Static_assert(sizeof(f10_offset) <= 648, "history budget");

void f10_offset_reset(f10_offset *s) {
    if (s) *s = (f10_offset){0};
}

int f10_offset_step(f10_offset *s, const double *x, const double *w, double cut) {
    if (!s || !x || !w || !isfinite(cut) || s->pos >= HISTORY ||
        s->full > 1 || s->high > 1) return -1;
    double base = 0., current = 0.;
    for (int j = 0; j < DIM; ++j) {
        base += x[j]*w[j];
        current += x[j]*w[DIM+j];
    }
    double score = base + (s->full ? current - s->past[s->pos] : 0.);
    if (!isfinite(score) || !isfinite(current)) return -1;
    int high = score > cut;
    int pulse = high && !s->high;
    s->high = (uint8_t)high;
    s->past[s->pos++] = current;
    if (s->pos == HISTORY) {
        s->pos = 0;
        s->full = 1;
    }
    return pulse;
}

#ifdef F10_OFFSET_PROBE
#include <stdio.h>

int main(void) {
    f10_offset s = {0}, other = {0};
    double x[DIM] = {1.}, w[2*DIM+1] = {0};
    w[DIM] = -1.;
    for (int j = 0; j < HISTORY; ++j)
        if (f10_offset_step(&s, x, w, 0.)) return 1;
    x[0] = NAN;
    if (f10_offset_step(&s, x, w, 0.) != -1 || s.pos != 0) return 2;
    x[0] = 0.;
    if (f10_offset_step(&s, x, w, 0.) != 1 || f10_offset_step(&s, x, w, 0.) ||
        f10_offset_step(&other, x, w, 0.)) return 3;
    f10_offset_reset(&s);
    if (s.full || s.high || s.pos || fread(w, sizeof(w), 1, stdin) != 1) return 4;
    int code;
    while ((code = getchar()) != EOF) {
        if (code == 0) {
            f10_offset_reset(&s);
            continue;
        }
        if (code != 1 || fread(x, sizeof(x), 1, stdin) != 1) return 5;
        int pulse = f10_offset_step(&s, x, w, w[2*DIM]);
        if (pulse < 0 || putchar(pulse) == EOF) return 6;
    }
    return ferror(stdin) || fflush(stdout) ? 7 : 0;
}
#endif

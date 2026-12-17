/* Research wrapper. Each stream queues only its own preceding pulse. */
#include "offset_history.c"

typedef struct {
    f10_offset history;
    uint8_t pending;
} f10_deferred;

_Static_assert(sizeof(f10_deferred) <= 656, "stream budget");

void f10_deferred_reset(f10_deferred *s) {
    if (s) *s = (f10_deferred){0};
}

int f10_deferred_step(f10_deferred *s, const double *x, const double *w, double cut) {
    if (!s || s->pending > 1) return -1;
    int next = f10_offset_step(&s->history, x, w, cut);
    if (next < 0) return -1;
    int pulse = s->pending;
    s->pending = (uint8_t)next;
    return pulse;
}

#ifdef F10_DEFERRED_PROBE
#include <stdio.h>

int main(void) {
    double x[DIM] = {1.}, w[2*DIM+1] = {1.};
    f10_deferred s = {0}, other = {0};
    if (f10_deferred_step(&s, x, w, 0.) ||
        f10_deferred_step(&other, x, w, 0.) ||
        f10_deferred_step(&s, x, w, NAN) != -1 ||
        f10_deferred_step(&s, x, w, 0.) != 1 ||
        f10_deferred_step(&s, x, w, 0.)) return 1;
    f10_deferred_reset(&other);
    if (f10_deferred_step(&other, x, w, 0.)) return 2;
    f10_deferred_reset(&s);
    if (fread(w, sizeof(w), 1, stdin) != 1) return 4;
    int code;
    while ((code = getchar()) != EOF) {
        if (!code) {
            f10_deferred_reset(&s);
            continue;
        }
        if (code != 1 || fread(x, sizeof(x), 1, stdin) != 1) return 5;
        int pulse = f10_deferred_step(&s, x, w, w[2*DIM]);
        if (pulse < 0 || putchar(pulse) == EOF) return 6;
    }
    return ferror(stdin) || fflush(stdout) ? 7 : 0;
}
#endif

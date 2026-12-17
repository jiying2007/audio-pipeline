/* Fixed model until reset. The input features are supplied by the host. */
#include <math.h>
#include <stdint.h>

typedef struct {
    double history[5];
    uint8_t pos, full;
} digit_state;

_Static_assert(sizeof(digit_state) <= 48, "projection budget");

void digit_reset(digit_state *s) {
    if (s) *s = (digit_state){0};
}

int digit_step(digit_state *s, const double *x, const double *model, unsigned mask) {
    if (!s || !x || !model || mask > 1 || s->pos >= 5 || s->full > 1 ||
        !isfinite(model[32])) return -1;
    double now = 0., diff = 0.;
    for (int i = 0; i < 16; ++i) {
        now += model[i]*x[i];
        diff += model[i+16]*x[i];
    }
    const double score = now + (s->full ? diff - s->history[s->pos] : 0.);
    if (!isfinite(score) || !isfinite(diff)) return -1;
    s->history[s->pos++] = diff;
    if (s->pos == 5) {
        s->pos = 0;
        s->full = 1;
    }
    return score > model[32] ? 1 + 2*(int)mask : 0;
}

#ifndef F10_NO_DRIVER
#include <stdio.h>
int main(void) {
    digit_state s = {0};
    double model[33], x[16];
    if (fread(model, sizeof(model), 1, stdin) != 1) return 2;
    int cmd;
    while ((cmd = getchar()) != EOF) {
        if (!cmd) {
            digit_reset(&s);
            continue;
        }
        if (cmd > 2 || fread(x, sizeof(x), 1, stdin) != 1) return 3;
        int code = digit_step(&s, x, model, (unsigned)(cmd-1));
        if (code < 0 || putchar(code) == EOF) return 4;
    }
    return ferror(stdin) || fflush(stdout);
}
#endif

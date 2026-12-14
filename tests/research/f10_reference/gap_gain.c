/* FE-F10-143. Synchronous, one-frame delayed float output. Host harness only. */
#include <math.h>
#include <stdio.h>
#include <string.h>

enum { FRAME = 160 };
typedef struct { unsigned previous; } gap_gain;

static int process(gap_gain *s, int missing, float *frame) {
    if (missing != 0 && missing != 1) return 1;
    for (unsigned i = 0; i < FRAME; ++i)
        if (!isfinite(frame[i])) return 1;
    if (s->previous) {
        for (unsigned i = 0; i < FRAME; ++i) frame[i] *= 0.875f;
    }
    s->previous = (unsigned)missing;
    return 0;
}

static int check(void) {
    gap_gain a = {0}, b = {0};
    float x[FRAME] = {8.f}, y[FRAME] = {-8.f};
    if (process(&a, 1, x) || x[0] != 8 || process(&b, 0, y) || y[0] != -8) return 4;
    if (!process(&a, 2, x) || process(&a, 0, x) || x[0] != 7) return 5;
    if (process(&a, 0, x) || x[0] != 7 || b.previous) return 6;
    x[FRAME-1] = NAN;
    return process(&a, 1, x) && !a.previous ? 0 : 7;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "check")) return check();
    if (argc != 1) return 1;
    gap_gain s = {0};
    for (int j = 0; j < 400; ++j) {
        float x[FRAME];
        int flag = fgetc(stdin);
        if (fread(x, sizeof(x), 1, stdin) != 1 || process(&s, flag, x)) return 2;
        if (fwrite(x, sizeof(x), 1, stdout) != 1) return 3;
    }
    return fgetc(stdin) == EOF && !ferror(stdin) && !fflush(stdout) ? 0 : 8;
}

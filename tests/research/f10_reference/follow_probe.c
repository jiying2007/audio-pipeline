/* Native binary research transport only. */
#include <stdio.h>
#include "follow_stream.c"

static follow_stream a, b;

static int check(void) {
    float quiet[161] = {0}, input[320] = {0}, out[160], other[160];
    if (follow_init(&a, quiet, NAN, 1) != -1 || follow_init(&a, quiet, 1, 1) ||
        follow_init(&b, quiet, 1, 1)) return 1;
    if (follow_step(&a, input, 2, out) != -1) return 2;
    input[2] = INFINITY;
    if (follow_step(&a, input, 1, out) != -1 || a.dsp.count) return 3;
    for (int j = 0; j < 250; ++j) {
        for (int i = 0; i < 320; ++i) input[i] = (float)((i*143+j*887)%65536-32768);
        if (follow_step(&a, input, 1, out) < 0) return 4;
        if (j == 100) {
            float zero[320] = {0};
            if (follow_step(&b, zero, 1, other) || b.dsp.count != 1 || a.dsp.count != 101)
                return 5;
            for (int i = 0; i < 160; ++i) if (other[i] != 0) return 6;
        }
    }
    if (follow_step(&a, input, 0, out) || a.dsp.count || a.dsp.pos ||
        follow_step(&a, input, 0, out)) return 7;
    for (int i = 0; i < 160; ++i) if (out[i] != input[2*i]) return 8;
    if (follow_init(&a, quiet, 1, 1) || follow_init(&b, quiet, 1, 1)) return 9;
    if (follow_step(&a, input, 1, out) != follow_step(&b, input, 1, other) ||
        memcmp(out, other, sizeof(out))) return 10;
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "check")) return check();
    float quiet[161], input[320], out[161];
    double ref[2];
    if (argc != 1 || fread(quiet, sizeof(float), 161, stdin) != 161 ||
        fread(ref, sizeof(double), 2, stdin) != 2 || follow_init(&a, quiet, ref[0], ref[1])) return 11;
    int flag;
    while ((flag = getchar()) != EOF) {
        if (fread(input, sizeof(float), 320, stdin) != 320) return 12;
        int vote = follow_step(&a, input, flag, out);
        if (vote < 0) return 13;
        out[160] = (float)vote;
        if (fwrite(out, sizeof(float), 161, stdout) != 161) return 14;
    }
    return ferror(stdin) || fflush(stdout) ? 15 : 0;
}

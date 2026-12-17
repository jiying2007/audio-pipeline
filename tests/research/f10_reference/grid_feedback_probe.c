#include <math.h>
#include <stdio.h>
#include <string.h>

/* One process receives one correction window, interleaved input and correction. */
int main(int argc, char **argv) {
    if (argc != 2 || (strcmp(argv[1], "off") && strcmp(argv[1], "on"))) return 2;
    const int feedback = !strcmp(argv[1], "on");
    double residue = 0;
    float pair[2];
    unsigned count = 0;
    for (;;) {
        size_t n = fread(pair, 1, sizeof pair, stdin);
        if (!n) break;
        if (n != sizeof pair || !isfinite(pair[0]) || !isfinite(pair[1]) ||
            fabsf(pair[0]) > 8 || fabsf(pair[1]) > 8 || ++count > 767) return 3;
        double value = ((double)pair[0] - pair[1]) + residue;
        float output = (float)value;
        residue = feedback ? value - output : 0;
        if (fwrite(&output, sizeof output, 1, stdout) != 1) return 4;
    }
    return !count || ferror(stdin) || fflush(stdout) ? 5 : 0;
}

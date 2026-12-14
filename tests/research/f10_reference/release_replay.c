/* FE-F10-258. Batch transport for paired C synthesis, no onset metadata. */
#include <stdio.h>
#include <follow_stream.c>

int main(void) {
    static follow_stream state[2];
    float quiet[161], hop[320], out[2][161];
    double cal[2];
    for (;;) {
        size_t bytes = fread(quiet, 1, sizeof(quiet), stdin);
        if (!bytes && feof(stdin) && !ferror(stdin)) break;
        if (bytes != sizeof(quiet) || fread(cal, 1, sizeof(cal), stdin) != sizeof(cal)) return 2;
        memset(state, 0, sizeof(state));
        for (int k = 0; k < 2; ++k)
            if (follow_init(&state[k], quiet, cal[0], cal[1])) return 3;
        for (int j = 0; j < 331; ++j) {
            const int flag = getchar();
            if (flag < 0 || flag > 1 || (!j && flag)) return 4;
            if (fread(hop, 1, sizeof(hop), stdin) != sizeof(hop)) return 5;
            for (int k = 0; k < 2; ++k) {
                offline_release = k && flag;
                int mask = follow_step(&state[k], hop, 1, out[k]);
                if (mask < 0 || offline_force != (k && flag && mask)) return 6;
                out[k][160] = (float)mask;
            }
            if (out[0][160] != out[1][160]) return 7;
            if (j && fwrite(out, 1, sizeof(out), stdout) != sizeof(out)) return 8;
        }
    }
    return fflush(stdout) ? 9 : 0;
}

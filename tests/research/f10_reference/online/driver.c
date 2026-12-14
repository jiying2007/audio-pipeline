/* Offline research transport. Each follow_stream is independently owned. */
#include <stdio.h>
#include "online.c"

static follow_stream first;

#ifdef ONLINE_SELF_TEST
static follow_stream second;
int main(void)
{
    float quiet[161] = {0}, hop[320], left[160], right[160];
    if (follow_init(&first, quiet, 1., 1.) || follow_init(&second, quiet, 1., 1.)) return 1;
    for (int n = 0; n < 220; ++n) {
        for (int i = 0; i < 320; ++i) hop[i] = (float)((i*17+n*101)%1031-515);
        const int a = follow_step(&first, hop, 1, left);
        const int b = follow_step(&second, hop, 1, right);
        if (a < 0 || a != b || memcmp(left, right, sizeof(left)) ||
            memcmp(&first.detector, &second.detector, sizeof(online_state))) return 2;
    }
    if (follow_step(&first, hop, 0, left) || first.detector.warm ||
        second.detector.count != 100 || first.detector.count || first.detector.request) return 3;
    hop[0] = NAN;
    if (follow_step(&second, hop, 0, right) != -1 || second.detector.count != 100 ||
        follow_step(&second, hop, 1, right) != -1 || second.detector.count != 100) return 4;
    if (follow_init(&second, quiet, 1., 1.) || second.detector.count || second.detector.warm) return 5;
    printf("%zu %zu\n", sizeof(follow_stream), sizeof(online_state));
    return 0;
}
#else
int main(void)
{
    float quiet[161], hop[320], output[162];
    double calibration[2];
    if (fread(quiet, sizeof(quiet), 1, stdin) != 1 ||
        fread(calibration, sizeof(calibration), 1, stdin) != 1 ||
        follow_init(&first, quiet, calibration[0], calibration[1])) return 1;
    int active;
    while ((active = getchar()) != EOF) {
        if (active > 1 || fread(hop, sizeof(hop), 1, stdin) != 1) return 2;
        int mask = follow_step(&first, hop, active, output);
        if (mask < 0) return 3;
        output[160] = (float)mask;
        output[161] = (float)first.detector.request;
        if (fwrite(output, sizeof(output), 1, stdout) != 1) return 4;
    }
    return ferror(stdin) || fflush(stdout);
}
#endif

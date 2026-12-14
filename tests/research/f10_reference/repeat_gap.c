/* NLMS only. The missing flag is known to the experiment, never inferred. */
#include "aec/ap_aec.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

_Static_assert(AP_AEC_CAP >= 768, "48 ms required");
static int16_t input[400][320];
static ap_aec_state_t state;

int main(int argc, char **argv) {
    const char *lengths[] = {"1", "2", "3", "10", "100"};
    int n = 0;
    if (argc != 2) return 1;
    for (int i = 0; i < 5; ++i)
        if (!strcmp(lengths[i], argv[1])) n = atoi(argv[1]);
    if (!n) return 1;
    if (fread(input, 1, sizeof(input), stdin) != sizeof(input) ||
        fgetc(stdin) != EOF || ferror(stdin)) return 2;
    /* Intact, single zero/ENERGY, double zero/ENERGY. */
    for (int arm = 0; arm < 5; ++arm) {
        ap_aec_backend_init(&state, 160, 768, 1);
        for (int f = 0; f < 400; ++f) {
            float mic[160], ref[160], out[160], echo[160];
            ap_aec_result_t result;
            int lost = (arm >= 3 && f == 198) || (arm && f >= 200 && f < 200+n);
            int pause = lost && (arm == 2 || arm == 4);
            for (int i = 0; i < 160; ++i) {
                mic[i] = input[f][i] / 32768.f;
                ref[i] = lost ? 0.f : input[f][160+i] / 32768.f;
            }
            ap_aec_backend_process(&state, 1, .22f, 160, mic, ref,
                                   out, echo, !pause, 0, &result);
            if (fwrite(out, sizeof(out), 1, stdout) != 1) return 3;
        }
    }
    return fflush(stdout) ? 4 : 0;
}

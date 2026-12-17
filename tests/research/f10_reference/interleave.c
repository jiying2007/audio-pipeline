/* Research-only ENERGY lifecycle probe. Input is two frame-major streams. */
#include "aec/ap_aec.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

unsigned f10_updates;
void f10_note(const ap_aec_state_t *s, float power) {
    (void)s;
    (void)power;
    f10_updates = 0;
}

static int16_t input[2][400][320];
static ap_aec_state_t streams[2];

int main(int argc, char **argv) {
    const char *lengths[] = {"1", "2", "3", "10", "100"};
    int n = 0;
    if (argc != 3 || (strcmp(argv[1], "AB") && strcmp(argv[1], "BA"))) return 1;
    for (int i = 0; i < 5; ++i)
        if (!strcmp(lengths[i], argv[2])) n = atoi(argv[2]);
    if (!n) return 1;
    if (fread(input, 1, sizeof(input), stdin) != sizeof(input) ||
        fgetc(stdin) != EOF || ferror(stdin)) return 2;
    for (int j = 0; j < 2; ++j)
        ap_aec_backend_init(&streams[j], 160, 768, 1);
    for (int f = 0; f < 400; ++f) {
        float out[2][160];
        for (int k = 0; k < 2; ++k) {
            int j = argv[1][k] - 'A';
            int lost = !j && f >= 200 && f < 200 + n;
            float mic[160], ref[160], echo[160];
            ap_aec_result_t result;
            for (int i = 0; i < 160; ++i) {
                mic[i] = input[j][f][i] / 32768.f;
                ref[i] = lost ? 0.f : input[j][f][160+i] / 32768.f;
            }
            ap_aec_backend_process(&streams[j], 1, .22f, 160, mic, ref,
                                   out[j], echo, !lost, 0, &result);
        }
        if (fwrite(out, sizeof(out), 1, stdout) != 1) return 3;
    }
    return fflush(stdout) ? 4 : 0;
}

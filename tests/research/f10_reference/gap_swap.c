/* GAP-27: offline interventions only. Never linked into the normal library. */
#include "aec/ap_aec.h"
#include <stdio.h>
#include <string.h>

_Static_assert(AP_AEC_CAP >= 768, "48 ms tail required");
unsigned f10_updates;
void f10_note(const ap_aec_state_t *s, float echo_power) {
    (void)s;
    (void)echo_power;
    f10_updates = 0;
}

static int16_t input[400][320];
static ap_aec_state_t clean, lost, state;

static void step(ap_aec_state_t *s, int frame, int gap, float mu, float *out) {
    float mic[160], ref[160], echo[160];
    ap_aec_result_t result;
    for (int i = 0; i < 160; ++i) {
        mic[i] = input[frame][i]/32768.f;
        ref[i] = gap ? 0.f : input[frame][160+i]/32768.f;
    }
    ap_aec_backend_process(s, 1, mu, 160, mic, ref, out, echo, !gap, 0, &result);
}

static void restore(int mask) {
    state = lost;
    if (mask & 1) memcpy(state.history, clean.history, sizeof(state.history));
    if (mask & 2) memcpy(state.weights, clean.weights, sizeof(state.weights));
}

int main(int argc, char **argv) {
    const int lengths[] = {1,2,3,10,100};
    const char *names[] = {"1","2","3","10","100"};
    int n = 0;
    if (argc != 2) return 1;
    for (int j = 0; j < 5; ++j)
        if (!strcmp(argv[1], names[j])) n = lengths[j];
    if (!n) return 1;
    if (fread(input, 1, sizeof(input), stdin) != sizeof(input) ||
        fgetc(stdin) != EOF || ferror(stdin)) return 2;
    float out[160];
    /* Replay each prefix from init. The generated ENERGY probe replaces
       missing and full_power on valid samples before any gap update. */
    ap_aec_backend_init(&clean, 160, 768, 1);
    ap_aec_backend_init(&lost, 160, 768, 1);
    for (int f = 0; f < 200+n; ++f) step(&clean, f, 0, .22f, out);
    for (int f = 0; f < 200+n; ++f) step(&lost, f, f >= 200, .22f, out);
    restore(3);
    if (memcmp(&state, &clean, sizeof(state))) return 3;
    /* Once the gap ends, ENERGY resets missing on every sample and
       refreshes full_power before using it. Branches cannot share a gap. */
    for (int freeze = 0; freeze <= 1; ++freeze) {
        for (int mask = 0; mask < 4; ++mask) {
            restore(mask);
            for (int f = 200+n; f < 250+n; ++f) {
                step(&state, f, 0, freeze ? 0.f : .22f, out);
                if (freeze && memcmp(state.weights, (mask & 2) ? clean.weights : lost.weights,
                                     sizeof(state.weights))) return 4;
                if (fwrite(out, 1, sizeof(out), stdout) != sizeof(out)) return 5;
            }
        }
    }
    return fflush(stdout) ? 6 : 0;
}

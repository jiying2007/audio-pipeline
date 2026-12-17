/* Diagnostic only. Reuse the exact periodic repair and frame storage. */
#define main period_original_main
#include "period_gap.c"
#undef main
#undef ap_aec_backend_process

static ap_aec_state_t prefix, before;

static int frame(int f, int lost, int repair, float mu, int emit) {
    float mic[160], ref[160], out[160], echo[160];
    ap_aec_result_t result;
    for (int i = 0; i < 160; ++i) {
        mic[i] = input[f][i] / 32768.f;
        ref[i] = lost ? 0.f : input[f][160+i] / 32768.f;
    }
    if (repair && !lost) restore_period(&state, ref);
    ap_aec_backend_process(&state, 1, mu, 160, mic, ref, out, echo, !lost, 0, &result);
    return emit && fwrite(out, sizeof(out), 1, stdout) != 1;
}

int main(int argc, char **argv) {
    const char *lengths[] = {"1", "2", "3", "10", "100"};
    int n = 0;
    if (argc != 2) return 1;
    for (int i = 0; i < 5; ++i)
        if (!strcmp(argv[1], lengths[i])) n = atoi(argv[1]);
    if (!n) return 1;
    if (fread(input, 1, sizeof(input), stdin) != sizeof(input) ||
        fgetc(stdin) != EOF || ferror(stdin)) return 2;
    ap_aec_backend_init(&state, 160, 768, 1);
    for (int f = 0; f < 198; ++f) frame(f, 0, 0, .22f, 0);
    prefix = state;
    /* intact, single ENERGY/period, double ENERGY/period */
    for (int arm = 0; arm < 5; ++arm) {
        int repair = arm == 2 || arm == 4;
        state = prefix;
        for (int f = 198; f < 200+n; ++f) {
            int lost = (arm >= 3 && f == 198) || (arm && f >= 200);
            frame(f, lost, repair, .22f, 0);
        }
        before = state;
        for (int freeze = 0; freeze <= 1; ++freeze) {
            state = before;
            for (int f = 200+n; f < 250+n; ++f) {
                if (frame(f, 0, repair, freeze ? 0.f : .22f, 1)) return 3;
                if (freeze && memcmp(state.weights, before.weights, sizeof(state.weights)))
                    return 4;
            }
        }
    }
    return fflush(stdout) ? 5 : 0;
}

/* ONLINE-22. Host only, one second of stereo samples, uncompressed history. */
#include "spatial.h"
#include <stdio.h>

#ifdef F10_PACKED_POWER
#error Calibration requires uncompressed observations
#endif

static f10_spatial_t state;

int main(void) {
    const float quiet[161] = {0}, drain[320] = {0};
    float hop[320], out[160];
    if (f10_spatial_init(&state, quiet)) return 1;
    for (int i = 0; i < 100; ++i) {
        if (fread(hop, 1, sizeof(hop), stdin) != sizeof(hop)) return 2;
        if (f10_spatial_process(&state, hop, 1, out)) return 3;
    }
    if (fgetc(stdin) != EOF || ferror(stdin)) return 4;
    if (f10_spatial_process(&state, drain, 1, out) ||
        state.count != 101 || state.pos != 0) return 5;
    return fwrite(state.history, 1, sizeof(state.history), stdout) != sizeof(state.history)
           || fflush(stdout) ? 6 : 0;
}

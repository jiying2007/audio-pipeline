#include "acoustic_guard.h"
#include <stdio.h>

int main(void) {
    int16_t in[4*ACOUSTIC_HOP], out[ACOUSTIC_HOP];
    const int spatial = acoustic_spatial_enabled();
    const size_t bytes = (spatial ? 4 : 2)*ACOUSTIC_HOP*sizeof(int16_t);
    acoustic_guard *g = acoustic_create();
    if (!g) return 1;
    fprintf(stderr, "state=%zu\n", acoustic_state_bytes());
    int status = 0;
    for (;;) {
        size_t n = fread(in, 1, bytes, stdin);
        if (ferror(stdin)) { status = 1; break; }
        if (!n) break;
        if (n != bytes) { status = 2; break; }
        if (acoustic_process(g, in, in+ACOUSTIC_HOP, spatial ? in+2*ACOUSTIC_HOP : NULL,
                        spatial ? in+3*ACOUSTIC_HOP : NULL, out, ACOUSTIC_HOP) ||
            fwrite(out, 1, sizeof(out), stdout) != sizeof(out)) {
            status = 3;
            break;
        }
    }
    acoustic_destroy(g);
    return status ? status : fflush(stdout) != 0;
}

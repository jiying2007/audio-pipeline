#include "f10_guard.h"
#include <stdio.h>

int main(void) {
    int16_t in[4*F10_HOP], out[F10_HOP];
    const int spatial = f10_spatial_enabled();
    const size_t bytes = (spatial ? 4 : 2)*F10_HOP*sizeof(int16_t);
    f10_guard *g = f10_create();
    if (!g) return 1;
    fprintf(stderr, "state=%zu\n", f10_state_bytes());
    int status = 0;
    for (;;) {
        size_t n = fread(in, 1, bytes, stdin);
        if (ferror(stdin)) { status = 1; break; }
        if (!n) break;
        if (n != bytes) { status = 2; break; }
        if (f10_process(g, in, in+F10_HOP, spatial ? in+2*F10_HOP : NULL,
                        spatial ? in+3*F10_HOP : NULL, out, F10_HOP) ||
            fwrite(out, 1, sizeof(out), stdout) != sizeof(out)) {
            status = 3;
            break;
        }
    }
    f10_destroy(g);
    return status ? status : fflush(stdout) != 0;
}

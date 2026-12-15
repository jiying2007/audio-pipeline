#include "acoustic_spectrum.h"
#include <stdio.h>
int main(void) {
    double input[2*SPECTRUM_HOP];
    int16_t output[SPECTRUM_HOP];
    acoustic_spectrum *s = spectrum_create();
    if (!s) return 1;
    fprintf(stderr, "state=%zu\n", spectrum_state_bytes());
    int rc = 0;
    for (;;) {
        size_t n = fread(input, 1, sizeof(input), stdin);
        if (ferror(stdin)) { rc = 1; break; }
        if (!n) break;
        if (n != sizeof(input) || spectrum_process(s, input, SPECTRUM_HOP, output)) {
            rc = 2; break;
        }
        if (fwrite(output, 1, sizeof(output), stdout) != sizeof(output)) { rc = 3; break; }
    }
    spectrum_destroy(s);
    return rc ? rc : fflush(stdout) != 0;
}

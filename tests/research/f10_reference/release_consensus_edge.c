/* Research-only. Bit 0/1: original 319/359. Bit 2/3: same without bins 44..55. */
#include <stdint.h>

typedef struct {
    uint8_t previous;
} f10_edge;

void f10_edge_reset(f10_edge *state) {
    if (state) state->previous = 0;
}

int f10_edge_step(f10_edge *state, unsigned flags) {
    if (!state || state->previous > 1 || flags > 15) return -1;
    unsigned joint = (flags & 12u) == 12u;
    int extra = joint && !state->previous && !(flags & 3u);
    state->previous = (uint8_t)joint;
    return extra;
}

#ifdef F10_EDGE_PROBE
#include <stdio.h>
int main(void) {
    f10_edge s = {0}, other = {0};
    if (f10_edge_step(NULL, 0) != -1 || f10_edge_step(&s, 12) != 1 ||
        f10_edge_step(&s, 16) != -1 || f10_edge_step(&s, 12) ||
        f10_edge_step(&other, 12) != 1) return 1;
    f10_edge_reset(&s);
    int code;
    while ((code = getchar()) != EOF) {
        if (code == 255) {
            f10_edge_reset(&s);
            continue;
        }
        int extra = f10_edge_step(&s, (unsigned)code);
        if (extra < 0) return 5;
        if (putchar(extra) == EOF) return 2;
    }
    return ferror(stdin) || fflush(stdout) ? 3 : 0;
}
#endif

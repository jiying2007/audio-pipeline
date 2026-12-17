/* Research only. Bits 0..3 are the original and band-removed decisions.
 * Bit 4 means that the current spatial mask allows release. */
#include <stdint.h>

enum { EDGE_HOPS = 20 };

typedef struct {
    uint8_t previous;
    uint8_t remaining;
} f10_edge_hold;

_Static_assert(sizeof(f10_edge_hold) == 2, "per-stream state");

void f10_edge_hold_reset(f10_edge_hold *s) {
    if (s) *s = (f10_edge_hold){0};
}

/* Return bit 0: raw supplemental request. Bit 1: effective supplement. */
int f10_edge_hold_step(f10_edge_hold *s, unsigned code) {
    if (!s || code > 31 || s->previous > 1 || s->remaining >= EDGE_HOPS)
        return -1;
    unsigned joint = (code & 12u) == 12u;
    int fire = joint && !s->previous && !(code & 3u);
    s->previous = (uint8_t)joint;
    if (!(code & 16u)) s->remaining = 0;
    else if (fire) s->remaining = EDGE_HOPS;
    int active = s->remaining != 0;
    if (active) --s->remaining;
    return fire | (active << 1);
}

#ifdef F10_EDGE_PROBE
#include <stdio.h>
int main(void) {
    f10_edge_hold s = {0}, other = {0};
    if (f10_edge_hold_step(NULL, 0) != -1 || f10_edge_hold_step(&s, 28) != 3 ||
        f10_edge_hold_step(&s, 32) != -1 || f10_edge_hold_step(&other, 16) ||
        f10_edge_hold_step(&other, 12) != 1 || f10_edge_hold_step(&other, 28))
        return 1;
    for (int i = 1; i < EDGE_HOPS; ++i)
        if (f10_edge_hold_step(&s, 28) != 2) return 1;
    if (f10_edge_hold_step(&s, 28) || f10_edge_hold_step(&s, 16) ||
        f10_edge_hold_step(&s, 28) != 3 || f10_edge_hold_step(&s, 0) ||
        f10_edge_hold_step(&s, 16)) return 1;
    f10_edge_hold_reset(&s);
    int code;
    while ((code = getchar()) != EOF) {
        if (code == 255) {
            f10_edge_hold_reset(&s);
            continue;
        }
        int out = f10_edge_hold_step(&s, (unsigned)code);
        if (out < 0) return 5;
        if (putchar(out) == EOF) return 2;
    }
    return ferror(stdin) || fflush(stdout) ? 3 : 0;
}
#endif

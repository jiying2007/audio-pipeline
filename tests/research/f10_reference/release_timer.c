#include "release_timer.h"

enum { HOLD_HOPS = 20 };
_Static_assert(sizeof(f10_release_timer) == 1, "one byte per stream");

void f10_release_reset(f10_release_timer *timer) {
    if (timer) timer->remaining = 0;
}

int f10_release_step(f10_release_timer *timer, unsigned mask,
                     unsigned original, unsigned support) {
    if (!timer || mask > 2 || original > 1 || support > 1 ||
        timer->remaining >= HOLD_HOPS) return -1;

    if (mask && support && !original) timer->remaining = HOLD_HOPS;
    int release = mask && (original || timer->remaining);
    if (timer->remaining) --timer->remaining;
    return release;
}

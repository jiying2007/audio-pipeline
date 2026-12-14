#include "release_previous.h"

_Static_assert(sizeof(f10_previous) == 2, "stream state");

int f10_previous_step(f10_previous *state, unsigned mask, unsigned requests) {
    if (!state || state->previous > 2 || requests > 3 || mask > 2) return -1;
    unsigned submit = state->previous ? requests : 0;
    int held = f10_release_step(&state->timer, mask, submit == 3, submit & 1);
    if (held < 0) return -1;
    state->previous = mask;
    return (int)(submit << 1) | (held || (mask && (submit & 2)));
}

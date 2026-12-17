#ifndef F10_RELEASE_PREVIOUS_H
#define F10_RELEASE_PREVIOUS_H
#include "release_timer.h"

typedef struct {
    f10_release_timer timer;
    uint8_t previous;
} f10_previous;

/* Zero per stream at start or discontinuity. Returns submitted bits << 1
 * plus the effective action, or -1 without changing state. */
int f10_previous_step(f10_previous *state, unsigned mask, unsigned requests);
#endif

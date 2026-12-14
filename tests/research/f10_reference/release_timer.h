#ifndef FE_F10_RELEASE_TIMER_H
#define FE_F10_RELEASE_TIMER_H

#include <stdint.h>

/* One zero-initialized instance per stream. Reset on stream discontinuity. */
typedef struct {
    uint8_t remaining;
} f10_release_timer;

void f10_release_reset(f10_release_timer *timer);
/* One 10 ms hop. Return 1 to release, 0 to retain, -1 on invalid input. */
int f10_release_step(f10_release_timer *timer, unsigned mask,
                     unsigned original, unsigned support);

#endif

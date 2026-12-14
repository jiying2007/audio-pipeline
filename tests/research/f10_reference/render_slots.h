/* GAP-28-B. One producer, fixed two-frame alignment, host research only. */
#ifndef F10_RENDER_SLOTS_H
#define F10_RENDER_SLOTS_H
#include <stdint.h>
#include <string.h>

typedef struct {
    uint64_t epoch, now;
    struct {
        uint64_t id;
        int16_t pcm[160];
    } slot[3];
} render_slots;

static void slot_reset(render_slots *s, uint64_t epoch) {
    memset(s, 0, sizeof(*s));
    s->epoch = epoch;
    s->now = 1;
}

static int slot_put(render_slots *s, uint64_t epoch, uint64_t id, const int16_t *pcm) {
    if (!pcm || epoch != s->epoch || !id || id > s->now || s->now-id > 2) return 0;
    const unsigned i = id%3;
    if (s->slot[i].id) return 0;
    memcpy(s->slot[i].pcm, pcm, sizeof(s->slot[i].pcm));
    s->slot[i].id = id;
    return 1;
}

/* Submit the returned samples before the next write. The first two
   positions are startup silence, independent of missing notifications. */
static const int16_t *slot_take(render_slots *s) {
    static const int16_t silence[160];
    const uint64_t frame = s->now++;
    if (frame <= 2) return silence;
    const uint64_t id = frame-2;
    const unsigned i = id%3;
    if (s->slot[i].id != id) return NULL;
    s->slot[i].id = 0;
    return s->slot[i].pcm;
}

#endif

#ifndef ACOUSTIC_RENDER_CACHE_H
#define ACOUSTIC_RENDER_CACHE_H

#include "acoustic_enhancer.h"
#include <stdint.h>
#include <string.h>

/* Caller-owned, single-threaded playback history. Zero-initialize one per
 * clock domain and reset with the enhancer on discontinuities. Push only
 * audio actually rendered, labelled in the capture timeline after sync. */
enum { ACOUSTIC_RENDER_SLOTS = 32 };
typedef struct {
    int16_t pcm[ACOUSTIC_RENDER_SLOTS][ECHO_HOP];
    uint64_t tag[ACOUSTIC_RENDER_SLOTS], newest;
    uint32_t present;
} acoustic_render_cache;

static inline void render_cache_reset(acoustic_render_cache *cache) {
    if (cache) memset(cache, 0, sizeof(*cache));
}

/* Increasing hop numbers, including gaps. Reject duplicate and late writes. */
static inline int render_cache_push(acoustic_render_cache *cache, uint64_t hop,
                                    const int16_t *pcm, size_t frames) {
    if (!cache || !pcm || frames != ECHO_HOP ||
        (cache->present && hop <= cache->newest)) return -1;
    unsigned slot = (unsigned)(hop % ACOUSTIC_RENDER_SLOTS);
    memmove(cache->pcm[slot], pcm, sizeof(cache->pcm[slot]));
    cache->tag[slot] = hop;
    cache->newest = hop;
    cache->present |= UINT32_C(1) << slot;
    return 0;
}

/* Borrowed until the next push/reset. A miss must remain a missing render.
 * Never substitute a neighbouring block or confuse real silence with loss. */
static inline const int16_t *render_cache_get(const acoustic_render_cache *cache,
                                              uint64_t hop) {
    if (!cache || hop > cache->newest || cache->newest-hop >= ACOUSTIC_RENDER_SLOTS)
        return NULL;
    unsigned slot = (unsigned)(hop % ACOUSTIC_RENDER_SLOTS);
    if (!(cache->present & (UINT32_C(1) << slot)) || cache->tag[slot] != hop)
        return NULL;
    return cache->pcm[slot];
}

/* Copy one capture window beginning at a known absolute playback sample.
 * The caller supplies a synchronized 16 kHz index, not a delay estimate.
 * Return 1 for a full window, 0 for missing history, -1 for invalid input.
 * Neither failure path changes the destination. */
static inline int render_cache_read_samples(const acoustic_render_cache *cache,
                                             uint64_t first, int16_t *out, size_t frames) {
    if (!cache || !out || frames != ECHO_HOP || first > UINT64_MAX-(ECHO_HOP-1))
        return -1;
    uintptr_t a = (uintptr_t)cache, b = (uintptr_t)out;
    if (a <= b ? b-a < sizeof(*cache) : a-b < ECHO_HOP*sizeof(*out)) return -1;
    uint64_t hop = first/ECHO_HOP;
    size_t offset = first%ECHO_HOP;
    const int16_t *head = render_cache_get(cache, hop);
    if (!head) return 0;
    const int16_t *tail = offset ? render_cache_get(cache, hop+1) : NULL;
    if (offset && !tail) return 0;
    size_t count = ECHO_HOP-offset;
    memcpy(out, head+offset, count*sizeof(*out));
    if (offset) memcpy(out+count, tail, offset*sizeof(*out));
    return 1;
}

/* Zero-initialize and clear on discontinuity. Both sample counters must
 * refer to the same instant, with independent origins. No phase estimate. */
enum { ACOUSTIC_CLOCK_POINTS = 9 };
typedef struct {
    struct { uint64_t capture, render; } point[ACOUSTIC_CLOCK_POINTS];
    unsigned count;
} acoustic_clock_tracker;

/* Observe about once per second at 16 kHz. Return 0 during warmup, 1 with
 * playback rate error, -1 on rejection (state and output unchanged). */
static inline int render_clock_observe(acoustic_clock_tracker *clock,
        uint64_t capture, uint64_t render, int *ppm) {
    if (!clock || !ppm || clock->count > ACOUSTIC_CLOCK_POINTS) return -1;
    acoustic_clock_tracker next = *clock;
    unsigned n = next.count;
    if (n) {
        uint64_t c = next.point[n-1].capture, r = next.point[n-1].render;
        if (capture <= c || render <= r || capture-c > 160000) return -1;
        uint64_t dc = capture-c, dr = render-r;
        if ((dc > dr ? dc-dr : dr-dc) > dc/500+2) return -1;
    }
    if (n == ACOUSTIC_CLOCK_POINTS) {
        --n;
        memmove(next.point, next.point+1, n*sizeof(next.point[0]));
    }
    next.point[n].capture = capture;
    next.point[n].render = render;
    next.count = ++n;
    if (n < 5 || capture-next.point[0].capture < 64000) {
        *clock = next;
        return 0;
    }
    /* Regress render minus capture against elapsed capture samples.
     * Subtract origins before conversion, even for counters above 2^53. */
    double x[ACOUSTIC_CLOCK_POINTS], y[ACOUSTIC_CLOCK_POINTS];
    double sx=0, sy=0, xx=0, xy=0;
    for (unsigned i=0; i<n; ++i) {
        x[i] = (double)(next.point[i].capture-next.point[0].capture);
        y[i] = (double)(next.point[i].render-next.point[0].render)-x[i];
        sx += x[i];
        sy += y[i];
        xx += x[i]*x[i];
        xy += x[i]*y[i];
    }
    double slope = (n*xy-sx*sy)/(n*xx-sx*sx);
    if (slope < -0.002 || slope > 0.002) return -1;
    double offset = (sy-slope*sx)/n;
    for (unsigned i=0; i<n; ++i) {
        double error = y[i]-(offset+slope*x[i]);
        if (error < -2 || error > 2) return -1;
    }
    *ppm = (int)(slope*1000000 + (slope < 0 ? -0.5 : 0.5));
    *clock = next;
    return 1;
}

/* Read at known playback positions first + phase/1e6 + i*(1 + ppm/1e6).
 * Supply the absolute position anew per capture hop. Positive ppm means
 * faster playback sampling. Linear interpolation needs the right neighbour
 * only for fractional positions. Same return contract as read_samples. */
static inline int render_cache_read_clocked(const acoustic_render_cache *cache,
        uint64_t first, unsigned phase, int ppm, int16_t *out, size_t frames) {
    enum { UNIT=1000000 };
    if (!cache || !out || frames!=ECHO_HOP || phase>=UNIT || ppm < -2000 || ppm>2000)
        return -1;
    if (!phase && !ppm) return render_cache_read_samples(cache,first,out,frames);
    uintptr_t a=(uintptr_t)cache, b=(uintptr_t)out;
    if (a<=b ? b-a<sizeof(*cache) : a-b<ECHO_HOP*sizeof(*out)) return -1;
    unsigned step=(unsigned)(UNIT+ppm);
    unsigned last=(phase+(ECHO_HOP-1)*step+UNIT-1)/UNIT;
    if (first>UINT64_MAX-last) return -1;
    unsigned index=(unsigned)(first%ECHO_HOP);
    const int16_t *blocks[3];
    unsigned end=(index+last)/ECHO_HOP;
    if (end>=3) return -1;
    for (unsigned j=0;j<=end;++j) {
        blocks[j]=render_cache_get(cache,first/ECHO_HOP+j);
        if (!blocks[j]) return 0;
    }
    for (unsigned i=0;i<ECHO_HOP;++i) {
        int sample=blocks[index/ECHO_HOP][index%ECHO_HOP];
        if (phase) {
            int next=blocks[(index+1)/ECHO_HOP][(index+1)%ECHO_HOP];
            int64_t value=(int64_t)sample*(UNIT-phase)+(int64_t)next*phase;
            sample=(int)((value+(value<0 ? -UNIT/2 : UNIT/2))/UNIT);
        }
        out[i]=(int16_t)sample;
        phase+=step;
        index+=phase/UNIT;
        phase%=UNIT;
    }
    return 1;
}

/* 16 kHz only. Both indices start at the same synchronized sample zero.
 * Pass &adapter.history to enhancer_process_indexed. Do not push directly
 * into history. A forward gap starts a new cache history. */
enum { ACOUSTIC_RENDER_10MS = 160 };
typedef struct {
    acoustic_render_cache history;
    int16_t pending[ECHO_HOP];
    uint64_t next_frame;
    size_t filled;
} acoustic_render_adapter;

static inline void render_adapter_reset(acoustic_render_adapter *adapter) {
    if (adapter) memset(adapter, 0, sizeof(*adapter));
}

/* Explicit loss on a continuous clock only. The next complete input frame
 * has index resume. Keep older complete hops for delayed capture, but
 * discard any partial hop and age history across the missing interval.
 * For an unknown discontinuity reset both adapter and enhancer instead. */
static inline int render_adapter_skip_to(acoustic_render_adapter *adapter,
                                         uint64_t resume) {
    if (!adapter || resume <= adapter->next_frame ||
        resume > (UINT64_MAX-(ACOUSTIC_RENDER_10MS-1))/ACOUSTIC_RENDER_10MS)
        return -1;
    uint64_t last = (resume*ACOUSTIC_RENDER_10MS-1)/ECHO_HOP;
    adapter->filled = 0;
    adapter->next_frame = resume;
    acoustic_render_cache *history = &adapter->history;
    for (unsigned i=0; i<ACOUSTIC_RENDER_SLOTS; ++i) {
        uint32_t bit = UINT32_C(1) << i;
        if ((history->present & bit) && last-history->tag[i] >= ACOUSTIC_RENDER_SLOTS)
            history->present &= ~bit;
    }
    return 0;
}

/* Return 1 when a complete hop is published, 0 when no complete hop is
 * available, -1 for invalid or non-increasing input. Never pad a hole. */
static inline int render_adapter_push(acoustic_render_adapter *adapter, uint64_t frame,
                                      const int16_t *pcm, size_t samples) {
    if (!adapter || !pcm || samples != ACOUSTIC_RENDER_10MS ||
        frame < adapter->next_frame ||
        frame > (UINT64_MAX-(ACOUSTIC_RENDER_10MS-1))/ACOUSTIC_RENDER_10MS)
        return -1;
    uint64_t start = frame * ACOUSTIC_RENDER_10MS;
    size_t offset = (size_t)(start % ECHO_HOP);
    if (frame != adapter->next_frame) {
        adapter->filled = 0;
        render_cache_reset(&adapter->history);
    }
    adapter->next_frame = frame+1;
    if (offset && !adapter->filled) {
        size_t skip = ECHO_HOP-offset;
        if (skip >= samples) return 0;
        pcm += skip;
        samples -= skip;
        offset = 0;
    }
    size_t room = ECHO_HOP-offset;
    size_t take = samples < room ? samples : room;
    memcpy(adapter->pending+offset, pcm, take*sizeof(*pcm));
    adapter->filled = offset+take;
    if (adapter->filled < ECHO_HOP) return 0;
    if (render_cache_push(&adapter->history, start/ECHO_HOP,
                          adapter->pending, ECHO_HOP)) return -1;
    adapter->filled = samples-take;
    if (adapter->filled)
        memcpy(adapter->pending, pcm+take, adapter->filled*sizeof(*pcm));
    return 1;
}

/* Use the primary signal whenever valid, including an all-zero hop. */
static inline int enhancer_process_indexed(acoustic_enhancer *s,
        const acoustic_render_cache *cache, uint64_t hop,
        const int16_t *left, const int16_t *right, const int16_t *render,
        int valid, size_t frames, int16_t *mono) {
    if (valid == 0) {
        render = render_cache_get(cache, hop);
        valid = render != NULL;
    }
    return enhancer_process_valid(s, left, right, render, valid, frames, mono);
}

#endif

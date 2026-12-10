#ifndef F10_REFERENCE_VALIDITY_H
#define F10_REFERENCE_VALIDITY_H

#include <stddef.h>
#include <stdint.h>

enum { F10_REF_BLOCK_SAMPLES = 160 };

typedef enum {
    F10_REF_UNKNOWN,
    F10_REF_PRESENT,
    F10_REF_CONFIRMED_MISSING,
    F10_REF_MIXED_KNOWN
} f10_ref_validity_t;

typedef struct {
    uint32_t pending;
    uint32_t present;
    uint32_t missing;
} f10_ref_builder_t;

/* Caller supplies source-level factual evidence; no inference from PCM contents. */
static inline f10_ref_validity_t
f10_ref_classify(const int16_t *pcm, size_t bytes, size_t expected_bytes,
                 int present_confirmed, int missing_confirmed)
{
    if (present_confirmed && !missing_confirmed && pcm && expected_bytes && bytes == expected_bytes)
        return F10_REF_PRESENT;
    if (!present_confirmed && missing_confirmed)
        return F10_REF_CONFIRMED_MISSING;
    return F10_REF_UNKNOWN;
}

static inline int
f10_ref_append(f10_ref_builder_t *builder, f10_ref_validity_t state, uint32_t count,
               f10_ref_validity_t *out, size_t capacity, size_t *written)
{
    uint32_t remaining = count;
    if (!builder || !written || builder->pending >= F10_REF_BLOCK_SAMPLES ||
        builder->present > builder->pending ||
        builder->missing > builder->pending - builder->present ||
        count > UINT32_MAX - builder->pending ||
        (state != F10_REF_UNKNOWN && state != F10_REF_PRESENT && state != F10_REF_CONFIRMED_MISSING))
        return -1;
    const uint32_t frames = (builder->pending + count) / F10_REF_BLOCK_SAMPLES;
    if (frames > capacity || (frames && !out))
        return -1;
    size_t emitted = 0;
    while (remaining) {
        const uint32_t free_samples = F10_REF_BLOCK_SAMPLES - builder->pending;
        const uint32_t n = remaining < free_samples ? remaining : free_samples;
        builder->pending += n;
        builder->present += state == F10_REF_PRESENT ? n : 0u;
        builder->missing += state == F10_REF_CONFIRMED_MISSING ? n : 0u;
        remaining -= n;
        if (builder->pending != F10_REF_BLOCK_SAMPLES)
            continue;
        f10_ref_validity_t block = F10_REF_UNKNOWN;
        if (builder->present == F10_REF_BLOCK_SAMPLES)
            block = F10_REF_PRESENT;
        else if (builder->missing == F10_REF_BLOCK_SAMPLES)
            block = F10_REF_CONFIRMED_MISSING;
        else if (builder->present + builder->missing == F10_REF_BLOCK_SAMPLES)
            block = F10_REF_MIXED_KNOWN;
        out[emitted++] = block;
        *builder = (f10_ref_builder_t){0};
    }
    *written = emitted;
    return 0;
}

typedef struct {
    f10_ref_validity_t previous;
    unsigned wait_frames;
    int trusted;
} f10_ref_adaptation_t;

/* A return of 1 permits half-step adaptation for this complete processing frame. */
static inline int f10_ref_reduce_step(f10_ref_adaptation_t *gate, f10_ref_validity_t frame)
{
    int reduce = 0;
    switch (frame) {
    case F10_REF_PRESENT:
        gate->trusted = 1;
        gate->wait_frames = 0;
        break;
    case F10_REF_MIXED_KNOWN:
        if (gate->previous == F10_REF_PRESENT)
            gate->wait_frames = 3;
        else
            gate->trusted = 0;
        break;
    case F10_REF_CONFIRMED_MISSING:
        if (gate->trusted && gate->wait_frames)
            --gate->wait_frames;
        else
            reduce = gate->trusted;
        break;
    default:
        gate->trusted = 0;
        gate->wait_frames = 0;
        break;
    }
    gate->previous = frame;
    return reduce;
}

#endif

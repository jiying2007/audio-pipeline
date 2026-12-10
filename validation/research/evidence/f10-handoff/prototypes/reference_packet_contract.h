#ifndef F10_REFERENCE_PACKET_CONTRACT_H
#define F10_REFERENCE_PACKET_CONTRACT_H

#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint64_t pts;
    uint64_t seq;
    uint32_t bytes;
    uint32_t epoch;
} f10_ref_packet_t;

typedef struct {
    uint32_t expected_bytes;
    uint32_t packet_ticks;
    uint32_t tolerance_ticks;
    uint32_t max_span_packets;
} f10_ref_packet_contract_t;

/* Reports only completed gaps before the current packet. Zero also covers unknown. */
static inline uint32_t
f10_ref_observed_gap(const f10_ref_packet_contract_t *contract,
                     const f10_ref_packet_t *previous,
                     const f10_ref_packet_t *current, int metadata_trusted)
{
    if (!metadata_trusted || !contract || !previous || !current ||
        !contract->expected_bytes || !contract->packet_ticks ||
        contract->tolerance_ticks >= contract->packet_ticks / 2u ||
        previous->bytes != contract->expected_bytes ||
        current->bytes != contract->expected_bytes ||
        previous->epoch != current->epoch ||
        current->seq <= previous->seq || current->pts <= previous->pts)
        return 0;
    const uint64_t span = current->seq - previous->seq;
    if (span < 2u || span > contract->max_span_packets)
        return 0;
    const uint64_t expected = span * contract->packet_ticks;
    const uint64_t elapsed = current->pts - previous->pts;
    const uint64_t error = elapsed > expected ? elapsed - expected : expected - elapsed;
    return error <= contract->tolerance_ticks ? (uint32_t)span - 1u : 0u;
}

#endif

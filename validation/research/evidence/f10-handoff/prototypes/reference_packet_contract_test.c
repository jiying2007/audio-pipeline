#include <assert.h>
#include <stdio.h>
#include "reference_packet_contract.h"

int main(void)
{
    const f10_ref_packet_contract_t spec = {256, 8000, 500, 17};
    const f10_ref_packet_t base = {100000, 10, 256, 7};
    f10_ref_packet_t next = {108000, 11, 256, 7};
    assert(f10_ref_observed_gap(&spec, &base, &next, 1) == 0);
    next = (f10_ref_packet_t){116100, 12, 256, 7};
    assert(f10_ref_observed_gap(&spec, &base, &next, 1) == 1);
    assert(f10_ref_observed_gap(&spec, &base, &next, 0) == 0);
    next.bytes = 128;
    assert(f10_ref_observed_gap(&spec, &base, &next, 1) == 0);
    next = (f10_ref_packet_t){116100, 12, 256, 8};
    assert(f10_ref_observed_gap(&spec, &base, &next, 1) == 0);
    next = (f10_ref_packet_t){116000, 11, 256, 7};
    assert(f10_ref_observed_gap(&spec, &base, &next, 1) == 0);
    next = (f10_ref_packet_t){108000, 12, 256, 7};
    assert(f10_ref_observed_gap(&spec, &base, &next, 1) == 0);
    next = (f10_ref_packet_t){140000, 15, 256, 7};
    assert(f10_ref_observed_gap(&spec, &base, &next, 1) == 4);
    next = (f10_ref_packet_t){90000, 15, 256, 7};
    assert(f10_ref_observed_gap(&spec, &base, &next, 1) == 0);
    next = (f10_ref_packet_t){140000, 9, 256, 7};
    assert(f10_ref_observed_gap(&spec, &base, &next, 1) == 0);
    next = (f10_ref_packet_t){244000, 28, 256, 7};
    assert(f10_ref_observed_gap(&spec, &base, &next, 1) == 0);
    puts("packet timing contract: synthetic continuity checks passed");
    return 0;
}

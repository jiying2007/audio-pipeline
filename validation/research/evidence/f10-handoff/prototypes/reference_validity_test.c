#include <assert.h>
#include <stdio.h>
#include "reference_validity.h"

int main(void)
{
    const int16_t quiet[128] = {0};
    assert(f10_ref_classify(quiet, sizeof(quiet), sizeof(quiet), 1, 0) == F10_REF_PRESENT);
    assert(f10_ref_classify(quiet, sizeof(quiet), sizeof(quiet), 0, 0) == F10_REF_UNKNOWN);
    assert(f10_ref_classify(quiet, 1, sizeof(quiet), 1, 0) == F10_REF_UNKNOWN);
    assert(f10_ref_classify(NULL, 0, sizeof(quiet), 0, 1) == F10_REF_CONFIRMED_MISSING);
    assert(f10_ref_classify(NULL, 0, sizeof(quiet), 1, 1) == F10_REF_UNKNOWN);
    assert(f10_ref_classify(NULL, 0, sizeof(quiet), 0, 0) == F10_REF_UNKNOWN);

    f10_ref_builder_t damaged = {64, UINT32_MAX, 65};
    size_t ignored = 0;
    assert(f10_ref_append(&damaged, F10_REF_PRESENT, 0, NULL, 0, &ignored) == -1);

    f10_ref_builder_t builder = {0};
    f10_ref_validity_t blocks[2];
    size_t count = 0;
    assert(f10_ref_append(&builder, F10_REF_PRESENT, 128, blocks, 2, &count) == 0 && count == 0);
    assert(f10_ref_append(&builder, F10_REF_CONFIRMED_MISSING, 128, blocks, 0, &count) == -1);
    assert(builder.pending == 128 && builder.present == 128 && builder.missing == 0);
    assert(f10_ref_append(&builder, F10_REF_CONFIRMED_MISSING, 128, blocks, 2, &count) == 0);
    assert(count == 1 && blocks[0] == F10_REF_MIXED_KNOWN && builder.missing == 96);
    assert(f10_ref_append(&builder, F10_REF_CONFIRMED_MISSING, 128, blocks, 2, &count) == 0);
    assert(count == 1 && blocks[0] == F10_REF_CONFIRMED_MISSING && builder.missing == 64);
    assert(f10_ref_append(&builder, F10_REF_UNKNOWN, 128, blocks, 2, &count) == 0);
    assert(count == 1 && blocks[0] == F10_REF_UNKNOWN && builder.pending == 32);

    builder = (f10_ref_builder_t){0}; /* route reset discards unassembled marks */
    for (size_t frame = 0, emitted = 0; frame < 5; ++frame) {
        assert(f10_ref_append(&builder, F10_REF_PRESENT, 128, blocks, 2, &count) == 0);
        for (size_t k = 0; k < count; ++k)
            assert(blocks[k] == F10_REF_PRESENT);
        emitted += count;
        if (frame == 4)
            assert(emitted == 4 && builder.pending == 0);
    }
    f10_ref_adaptation_t gate = {0};
    assert(!f10_ref_reduce_step(&gate, F10_REF_CONFIRMED_MISSING));
    assert(!f10_ref_reduce_step(&gate, F10_REF_PRESENT));
    assert(f10_ref_reduce_step(&gate, F10_REF_CONFIRMED_MISSING));
    assert(!f10_ref_reduce_step(&gate, F10_REF_PRESENT));
    assert(!f10_ref_reduce_step(&gate, F10_REF_MIXED_KNOWN));
    for (unsigned i = 0; i < 3; ++i)
        assert(!f10_ref_reduce_step(&gate, F10_REF_CONFIRMED_MISSING));
    assert(f10_ref_reduce_step(&gate, F10_REF_CONFIRMED_MISSING));
    assert(!f10_ref_reduce_step(&gate, F10_REF_UNKNOWN));
    assert(!f10_ref_reduce_step(&gate, F10_REF_CONFIRMED_MISSING));
    assert(!f10_ref_reduce_step(&gate, F10_REF_PRESENT));
    assert(f10_ref_reduce_step(&gate, F10_REF_CONFIRMED_MISSING));
    puts("reference validity: synthetic transition checks passed");
    return 0;
}

cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "6f78154536df9fc73d5991aff61bf24277be984c8609f70ae165c3941536d532" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-232 and fresh output")
endif()
file(READ "${BASE}" code)
string(REPLACE "float snapshot[768];" "float snapshot[2][768];\n    unsigned next, phase;" code "${code}")
string(REPLACE "ap_kernel_dot_f32(c->snapshot," "ap_kernel_dot_f32(c->snapshot[c->next]," code "${code}")
string(REPLACE [=[    if (missing) {
        /* Keep the original snapshot across overlapping repairs. */
        if (!s->missing && !c->live && s->active_taps == 768 && s->taps == 768)
            memcpy(c->snapshot, s->weights, sizeof(c->snapshot));
        return;
    }]=] [=[    if (missing) return;
    /* The next slot to overwrite contains the older checkpoint, or initial zeros. */
    if (!s->missing && !c->live && s->active_taps == 768 && s->taps == 768) {
        if (!c->phase) {
            memcpy(c->snapshot[c->next], s->weights, sizeof(c->snapshot[0]));
            c->next ^= 1u;
        }
        c->phase = (c->phase + 1u) % 16u;
    }]=] code "${code}")
if(NOT code MATCHES "c->phase =" OR NOT code MATCHES "snapshot\\[c->next\\], c->sample")
    message(FATAL_ERROR "History hook drift")
endif()
file(WRITE "${OUT}" "${code}")

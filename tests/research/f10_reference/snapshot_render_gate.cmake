cmake_minimum_required(VERSION 3.16)
set(dest "${OUT}")
if(EXISTS "${dest}")
    message(FATAL_ERROR "Expected fresh output")
endif()
set(OUT "${dest}.291")
include("${CMAKE_CURRENT_LIST_DIR}/snapshot_interval.cmake")
file(SHA256 "${OUT}" digest)
if(NOT digest STREQUAL "9f0b4d632339f17512e63f6435eed80c6e150f47d1062ab57b720b1f660ebdb1")
    message(FATAL_ERROR "Unexpected snapshot source")
endif()
file(READ "${OUT}" source)
string(REPLACE "    float confidence;" [=[    float confidence;
    unsigned hold, missing, repeated, apply;]=] source "${source}")
string(REPLACE "static void advance_correction" [=[static void gate_start(correction_t *c, int lost) {
    if (lost && !c->missing) {
        c->repeated = c->hold != 0;
    } else if (!lost && c->missing) {
        const float low = c->repeated ? 4.f/16 : 151.f/256;
        const float high = c->repeated ? 5.f/16 : 152.f/256;
        c->apply = c->confidence >= low && c->confidence <= high;
        c->hold = 5;
    }
    c->missing = lost != 0;
    if (!lost && c->hold) --c->hold;
}

static int check_gate(void) {
    correction_t c = {0};
    gate_start(&c, 1);
    gate_start(&c, 0);
    if (c.apply) return 23;
    for (unsigned i = 0; i < 4; ++i) gate_start(&c, 0);
    for (unsigned i = 0; i < 4; ++i) {
        gate_start(&c, 1);
        gate_start(&c, 1);
        c.confidence = (150.f+i)/256;
        gate_start(&c, 0);
        if (c.repeated || c.apply != (i == 1 || i == 2)) return 24;
        gate_start(&c, 1);
        gate_start(&c, 1);
        c.confidence = (3.f+i)/16;
        gate_start(&c, 0);
        if (!c.repeated || c.apply != (i == 1 || i == 2)) return 25;
        for (unsigned j = 0; j < 4; ++j) gate_start(&c, 0);
    }
    return 0;
}

static void advance_correction]=] source "${source}")
string(REPLACE "if (check_correction()) return 18;" "if (check_gate()) return 27;\n    if (check_correction()) return 18;" source "${source}")
string(REPLACE "if (i+1 < c->live" "if (c->apply && i+1 < c->live" source "${source}")
string(REPLACE "            correct_output(&correction," "            gate_start(&correction, pause);\n            correct_output(&correction," source "${source}")
if(NOT source MATCHES "gate_start.*pause" OR NOT source MATCHES "c->apply &&")
    message(FATAL_ERROR "Missing render gate")
endif()
file(WRITE "${dest}" "${source}")

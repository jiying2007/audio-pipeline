cmake_minimum_required(VERSION 3.16)
set(dest "${OUT}")
if(EXISTS "${dest}")
    message(FATAL_ERROR "Expected fresh output")
endif()
set(OUT "${dest}.291")
include("${CMAKE_CURRENT_LIST_DIR}/snapshot_interval.cmake")
file(SHA256 "${OUT}" digest)
if(NOT digest STREQUAL "9f0b4d632339f17512e63f6435eed80c6e150f47d1062ab57b720b1f660ebdb1")
    message(FATAL_ERROR "Unexpected interval probe")
endif()
file(READ "${OUT}" source)
string(REPLACE "correct_output(const correction_t *c" "correct_output(correction_t *c" source "${source}")
string(REPLACE "    float confidence;" [=[    float confidence;
    double ratio_test[32], frame_margin;
    unsigned cursor, available, hold, apply;]=] source "${source}")
string(REPLACE "static void advance_correction" [=[static void mark_loss(correction_t *c) {
    if (!c->hold) {
        double margin = 0;
        for (unsigned j = 0; j < 16; ++j)
            margin += c->ratio_test[(c->cursor+j)%32u];
        c->apply = c->available == 32 && margin > 0;
    }
    c->hold = 5;
    c->available = c->cursor = 0;
}

static void observe(correction_t *c, double margin) {
    if (c->hold) --c->hold;
    c->ratio_test[c->cursor] = margin;
    c->cursor = (c->cursor + 1u)%32u;
    if (c->available < 32) ++c->available;
}

static int check_gate(void) {
    correction_t c = {0};
    mark_loss(&c);
    if (c.apply) return 23;
    for (int i = 0; i < 32; ++i) observe(&c, 0.);
    mark_loss(&c);
    if (c.apply) return 24;
    for (int i = 0; i < 33; ++i) observe(&c, i <= 16 ? 1. : -1.);
    mark_loss(&c);
    if (!c.apply) return 25;
    for (int i = 0; i < 4; ++i) observe(&c, -1.);
    mark_loss(&c);
    if (!c.apply) return 26;
    for (int i = 0; i < 5; ++i) observe(&c, -1.);
    mark_loss(&c);
    return c.apply ? 27 : 0;
}

static void advance_correction]=] source "${source}")
string(REPLACE "if (check_correction()) return 18;" "if (check_gate()) return 28;\n    if (check_correction()) return 18;" source "${source}")
string(REPLACE "if (i+1 < c->live" "if (c->apply && i+1 < c->live" source "${source}")
string(REPLACE "            prepare_reference(&state" "            if (pause) mark_loss(&correction);\n            prepare_reference(&state" source "${source}")
string(REPLACE "        if (c->apply && i+1" [=[        c->frame_margin += (double)mic[i]*mic[i] - 2.0*(double)e*e;
        if (c->apply && i+1]=] source "${source}")
string(REPLACE "            advance_correction(&correction);" [=[            if (!pause) observe(&correction, correction.frame_margin);
            correction.frame_margin = 0;
            advance_correction(&correction);]=] source "${source}")
if(NOT source MATCHES "if .pause. mark_loss" OR NOT source MATCHES "if .!pause. observe" OR NOT source MATCHES "c->apply &&")
    message(FATAL_ERROR "Missing gate")
endif()
file(WRITE "${dest}" "${source}")

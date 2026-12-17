# FE-F10-185. Only the older lag-comparison samples use the carry.
include("${CMAKE_CURRENT_LIST_DIR}/cycle_blend.cmake")
file(READ "${OUT}" body)
string(REPLACE "static int restore_period(ap_aec_state_t *s, const float *ref, unsigned received) {" [=[typedef struct {
    float data[80];
    unsigned valid;
} match_tail_t;

static double lag_score(const float *end, unsigned lag, unsigned received, const match_tail_t *tail) {
    const float *past = end-80-lag;
    if (!tail->valid || !received || lag+80 <= received || lag > received)
        return similarity(end-80, past);
    const unsigned overlap = lag+80-received;
    float comparison[80];
    for (unsigned i = 0; i < 80; ++i)
        comparison[i] = i < overlap ? tail->data[80-overlap+i] : past[i];
    return similarity(end-80, comparison);
}

static int restore_period(ap_aec_state_t *s, const float *ref, unsigned received, match_tail_t *tail) {]=] body "${body}")
string(REPLACE "similarity(end-80, end-80-lag)" "lag_score(end, lag, received, tail)" body "${body}")
string(REPLACE "if (!(gain > 0)) return 0;" [=[if (!(gain > 0)) return 0;
    if (lost >= 80)
        for (unsigned i = 0; i < 80; ++i)
            tail->data[i] = gain*cycle[(lost-80+i)%period];
    tail->valid = lost >= 80;]=] body "${body}")
string(REPLACE "unsigned *received," "unsigned *received, match_tail_t *tail," body "${body}")
string(REPLACE "int filled = restore_period(s, ref, *received);" "int filled = restore_period(s, ref, *received, tail);\n        if (!filled) tail->valid = 0;" body "${body}")
string(REPLACE "if (*received >= s->active_taps) *received = 0;" "if (*received >= s->active_taps) { *received = 0; tail->valid = 0; }" body "${body}")
string(REPLACE "unsigned span = 0;" "unsigned span = 0;\n        match_tail_t tail = {0};" body "${body}")
string(REPLACE "prepare_reference(&state, &span, ref," "prepare_reference(&state, &span, &tail, ref," body "${body}")
string(REPLACE "float ramp[160]" [=[match_tail_t tail = {0}, other = {0};
    float sample[240];
    for (unsigned i = 0; i < 240; ++i) sample[i] = i < 80 ? -1.f : 1.f;
    for (unsigned i = 0; i < 80; ++i) tail.data[i] = 1.f;
    tail.valid = 1;
    if (lag_score(sample+240, 160, 160, &tail) != 1 ||
        lag_score(sample+240, 160, 160, &other) != 0 ||
        lag_score(sample+240, 130, 160, &tail) != 1 ||
        lag_score(sample+240, 80, 160, &tail) != 1) return 13;
    tail.valid = 0;
    float ramp[160]]=] body "${body}")
foreach(n 79 80 159 160)
    string(REPLACE "restore_period(&s, ref, ${n})" "restore_period(&s, ref, ${n}, &tail)" body "${body}")
endforeach()
# The two synthetic lengths share a ring snapshot, not a prior repair.
string(REPLACE "    if (!restore_period(&s, ref, 159, &tail)" "    tail.valid = 0;\n    if (!restore_period(&s, ref, 159, &tail)" body "${body}")
string(REPLACE "    if (!restore_period(&s, ref, 160, &tail)" "    tail.valid = 0;\n    if (!restore_period(&s, ref, 160, &tail)" body "${body}")
string(REPLACE "prepare_reference(&s, &received, ref," "prepare_reference(&s, &received, &tail, ref," body "${body}")
string(REPLACE "return received ? 10 : 0;" [=[if (received || tail.valid) return 10;
    tail.valid = 1;
    s.missing = s.active_taps;
    prepare_reference(&s, &received, &tail, ref, 0);
    return tail.valid ? 14 : 0;]=] body "${body}")
if(NOT body MATCHES "lag_score.end, lag" OR NOT body MATCHES "tail->data.i. = gain")
    message(FATAL_ERROR "Missing isolated history")
endif()
file(WRITE "${OUT}" "${body}")

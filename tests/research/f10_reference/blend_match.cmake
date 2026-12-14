# FE-F10-184. Switch only the older member of the lag comparison.
include("${CMAKE_CURRENT_LIST_DIR}/blend_factorial.cmake")
file(READ "${OUT}" body)
string(REPLACE "static int enable_blend" [=[static const float *match_end;
static unsigned trace_arm;
static int enable_blend]=] body "${body}")
string(REPLACE "similarity(end-80, end-80-lag)" "similarity(end-80, (match_end ? match_end : end)-80-lag)" body "${body}")
string(REPLACE "if (!(gain > 0)) return 0;" [=[if (!(gain > 0)) return 0;
    if (match_end) {
        if (received && period > received) abort();
        fprintf(stderr, "%u %u %a\n", trace_arm, period, (double)gain);
    }]=] body "${body}")
string(REPLACE "static ap_aec_state_t state;" "static ap_aec_state_t state, donor, original;" body "${body}")
string(REPLACE "00, 10, 01, 11" "B, donor, F, M, H" body "${body}")
string(REPLACE "arm < 6" "arm < 7" body "${body}")
string(REPLACE "enable_blend = arm >= 2 && ((arm-2) & (f == 199 ? 1 : 2));" [=[enable_blend = arm == 3 && f == 199;
            if (f == 200) {
                if (arm == 2) original = state;
                if (arm == 3) donor = state;
                if (arm == 4 || arm == 6)
                    memcpy(state.history, donor.history, sizeof(state.history));
            }
            match_end = NULL;
            if (arm >= 2 && f == 200+n) {
                trace_arm = (unsigned)arm;
                const ap_aec_state_t *source = arm == 3 || arm >= 5 ? &donor : &original;
                match_end = source->history + source->pos + AP_AEC_CAP;
                if (n <= 3 && memcmp(match_end-160,
                    state.history+state.pos+AP_AEC_CAP-state.missing-160, 160*sizeof(float))) return 5;
            }]=] body "${body}")
if(NOT body MATCHES "match_end-160" OR NOT body MATCHES "match_end [?] match_end")
    message(FATAL_ERROR "Missing match switch")
endif()
file(WRITE "${OUT}" "#include <stdio.h>\n#include <stdlib.h>\n${body}")

# FE-F10-174. Add one frame of per-stream power history.
include("${CMAKE_CURRENT_LIST_DIR}/mid_concentration.cmake")
file(READ "${BASE}/spatial.h" header)
string(REPLACE "double sum[48];" "double sum[48];\n    float prior_mid[48];" header "${header}")
file(WRITE "${OUT}/spatial.h" "${header}")
file(READ "${OUT}/spatial.c" body)
string(REPLACE "history = 0, squares = 0;" "history = 0, squares = 0, prior = 0, dot = 0;" body "${body}")
string(REPLACE "squares += (double)p*p;" [=[squares += (double)p*p;
            const double last = s->prior_mid[j];
            prior += last*last;
            dot += last*p;
            s->prior_mid[j] = p;]=] body "${body}")
string(REPLACE "total*total <= 12*squares)" "total*total <= 12*squares &&\n        prior > 0 && 2*dot*dot >= squares*prior)" body "${body}")
string(REPLACE "s->count = s->pos = 0;" "s->count = s->pos = 0;\n        memset(s->prior_mid, 0, sizeof(s->prior_mid));" body "${body}")
if(NOT body MATCHES "2[*]dot[*]dot" OR NOT body MATCHES "memset.s->prior_mid")
    message(FATAL_ERROR "Missing history test or reset")
endif()
file(WRITE "${OUT}/spatial.c" "${body}")
file(READ "${BASE}/follow_probe.c" probe)
string(REPLACE "return 7;" [=[return 7;
    for (int j = 0; j < 48; ++j) if (a.dsp.prior_mid[j] != 0) return 27;]=] probe "${probe}")
file(WRITE "${OUT}/follow_probe.c" "${probe}")

# FE-F10-128: keep the two best historic lags, rank them by the existing gain.
set(src "${CMAKE_CURRENT_LIST_DIR}/period_gap.c")
file(SHA256 "${src}" sha)
if(NOT sha STREQUAL "2a35ea765b62ee9ca525f775b596ffef57d0ffd8c6e6c5a1a7fd56c483c63265"
   OR NOT IS_ABSOLUTE "${OUT}" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen FE-F10-107 and fresh output")
endif()
file(READ "${src}" code)
string(REPLACE "unsigned period = 0;" "unsigned period = 0, second = 0;" code "${code}")
string(REPLACE "double best = 0;" "double best = 0, runner_up = 0;" code "${code}")
string(REPLACE [=[            period = lag;
            best = score;]=] [=[            second = period;
            runner_up = best;
            period = lag;
            best = score;
        } else if (score > runner_up) {
            second = lag;
            runner_up = score;]=] code "${code}")
string(REPLACE "    if (!(gain > 0)) return;" [=[    if (second) {
        const float *other = end-second;
        for (unsigned i = 0; i < 80; ++i) predicted[i] = other[(lost+i)%second];
        const float alternative = (float)(runner_up*similarity(ref, predicted));
        if (alternative > gain) {
            gain = alternative;
            period = second;
            cycle = other;
        }
    }
    if (!(gain > 0)) return;]=] code "${code}")
if(NOT code MATCHES "runner_up = score" OR NOT code MATCHES "cycle = other")
    message(FATAL_ERROR "Missing second period")
endif()
file(WRITE "${OUT}" "${code}")

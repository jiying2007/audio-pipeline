cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "77d1b6a3f18c2c988e75f016c54c123176916baee175ebf0eae459602f7a51c5" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 349 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "            out[i] -= nearbyintf((c->confidence*delta)*0x1p23f)*0x1p-23f;"
[=[            const float units = nearbyintf((c->confidence*delta)*0x1p23f);
            const double step = copysign(0x1p-23, units);
            const double target = (double)e - units*0x1p-23;
            if ((double)(float)target == target) {
                out[i] = (float)target;
            } else if (fabsf(units) <= 0x1p24f) {
                unsigned lo = 0, hi = (unsigned)fabsf(units);
                while (hi-lo > 1) {
                    unsigned mid = lo+(hi-lo)/2;
                    const double value = (double)e - mid*step;
                    if ((double)(float)value == value) lo = mid;
                    else hi = mid;
                }
                out[i] = (float)((double)e - lo*step);
            }]=] code "${code}")
if(NOT code MATCHES "hi-lo")
    message(FATAL_ERROR "No substitution")
endif()
file(WRITE "${OUT}" "${code}")

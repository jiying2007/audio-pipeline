cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "f95e729a50a6a3408972723ffb7b9d86f537facafc423b2e498166a6b6a50ab9" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 342 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE [=[            if (c->repeated)
                out[i] -= c->confidence*delta;
            else
                out[i] = fmaf(-c->confidence, delta, out[i]);]=]
    "            out[i] -= nearbyintf((c->confidence*delta)*0x1p23f)*0x1p-23f;" code "${code}")
if(NOT code MATCHES "nearbyintf")
    message(FATAL_ERROR "No substitution")
endif()
file(WRITE "${OUT}" "${code}")

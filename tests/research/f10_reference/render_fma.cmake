cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "7e777e2298696a8e3ed1fd0ed05dda474b663e17478ece8770631f05c20de221" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 314 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "            out[i] -= c->confidence*delta;" [=[            if (c->repeated)
                out[i] -= c->confidence*delta;
            else
                out[i] = fmaf(-c->confidence, delta, out[i]);]=] code "${code}")
file(WRITE "${OUT}" "#include <math.h>\n" "${code}")

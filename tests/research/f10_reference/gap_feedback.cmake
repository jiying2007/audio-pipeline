cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "77d1b6a3f18c2c988e75f016c54c123176916baee175ebf0eae459602f7a51c5" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 349 and unused output")
endif()
file(READ "${BASE}" code)
string(REPLACE "correct_output(const correction_t *c," "correct_output(correction_t *c," code "${code}")
string(REPLACE "    float confidence;" "    float confidence;\n    double residue;" code "${code}")
string(REPLACE "            out[i] -= nearbyintf((c->confidence*delta)*0x1p23f)*0x1p-23f;"
[=[            if (offset == (c->repeated ? 0u : 448u)) c->residue = 0;
            const double units = nearbyintf((c->confidence*delta)*0x1p23f);
            const double gain = c->repeated ? 4097.0/4096.0 : 4095.0/4096.0;
            const double value = ((double)out[i] - nearbyint(units*gain)*0x1p-23) + c->residue;
            out[i] = (float)value;
            c->residue = value - out[i];]=] code "${code}")
if(NOT code MATCHES "nearbyint\\(units")
    message(FATAL_ERROR "Missing correction")
endif()
file(WRITE "${OUT}" "${code}")

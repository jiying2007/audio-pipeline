cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "51d0293c79a9e31e3762c8c0b4615adf0a1d6295469eea73a5c4186e29cd402c" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected 392 source and unused output")
endif()
file(READ "${BASE}" code)
string(REPLACE "            out[i] = (float)value;\n            c->residue = value - out[i];"
[=[            const float corrected = (float)value;
            c->residue = value - corrected;
            const int write = c->repeated ? offset < 48u :
                ((offset >= 448u && offset < 462u) ||
                 (offset >= 466u && offset < 484u) ||
                 (offset >= 512u && offset < 518u));
            if (write) out[i] = corrected;]=] code "${code}")
if(NOT code MATCHES "offset < 48u")
    message(FATAL_ERROR "Missing write mask")
endif()
file(WRITE "${OUT}" "${code}")

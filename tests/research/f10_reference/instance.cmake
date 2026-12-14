# Generate only into a new, private directory. Never mix these objects with the library.
set(header "${CMAKE_CURRENT_LIST_DIR}/../../../src/aec/ap_aec.h")
file(SHA256 "${header}" h)
file(SHA256 "${ENERGY}" e)
if(NOT h STREQUAL "407dfaa993f9644d6b38eaf99556413acd394097deec33bc3a4d9fae28dec555"
   OR NOT e STREQUAL "d2b2df696272b2de465339e1409d652b52d4690a9c03a702d9ca45e67f682939")
  message(FATAL_ERROR "Unexpected ENERGY source or state layout")
endif()
if(NOT IS_ABSOLUTE "${OUT}" OR EXISTS "${OUT}")
  message(FATAL_ERROR "Expected a fresh absolute output directory")
endif()
file(READ "${header}" layout)
string(REPLACE "uint32_t pos, adapt_phase;"
               "uint32_t pos, adapt_phase, missing;\n    float full_power;" layout "${layout}")
file(READ "${ENERGY}" body)
string(REPLACE "static uint32_t missing; " "" body "${body}")
string(REPLACE "static float full_power; " "" body "${body}")
string(REPLACE "; const float step =" ";\n                const float step =" body "${body}")
string(REPLACE "missing" "state->missing" body "${body}")
string(REPLACE "full_power" "state->full_power" body "${body}")
string(REPLACE "state->pos = 0u;"
               "state->pos = 0u;\n    state->missing = 0u;\n    state->full_power = 0.f;" body "${body}")
string(REPLACE "++f10_updates; " "" body "${body}")
string(REPLACE " f10_note(state, result->echo_energy);" "" body "${body}")
string(REPLACE "extern unsigned f10_updates;\nvoid f10_note(const ap_aec_state_t *, float);\n"
               "" body "${body}")
file(MAKE_DIRECTORY "${OUT}/aec")
file(WRITE "${OUT}/aec/ap_aec.h" "${layout}")
file(WRITE "${OUT}/instance.c" "${body}")

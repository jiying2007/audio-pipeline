# Derive the cubic variant from the unchanged quadratic control.
if(NOT OUT OR EXISTS "${OUT}")
  message(FATAL_ERROR "Expected unused OUT")
endif()
set(target "${OUT}")
set(OUT "${target}.quadratic")
include("${CMAKE_CURRENT_LIST_DIR}/gap_shape.cmake")
file(READ "${OUT}" code)
string(REPLACE "double m[FRAME];" "double m[FRAME], q[FRAME];" code "${code}")
set(cubic [=[q[i] = mm;
    }
    for (unsigned i = 0; i < FRAME; ++i) {
        double t = (q[i ? i-1 : 0] + 2.0*q[i] + q[i+1 < FRAME ? i+1 : i]) * .25;
        x[i] = (float)(3*m[i] - 3*q[i] + t);]=])
string(REPLACE "x[i] = (float)(2*m[i] - mm);" "${cubic}" code "${code}")
string(REPLACE "x[0] != 7 || x[1] != 1.5f || x[2] != -.5f"
  "x[0] != 7.375f || x[1] != 1.125f || x[2] != -.625f || x[3] != .125f" code "${code}")
file(WRITE "${target}" "${code}")

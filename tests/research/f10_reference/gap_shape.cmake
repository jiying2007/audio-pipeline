# Build the FE-F10-144 variant without editing the frozen FE-F10-143 driver.
set(src "${CMAKE_CURRENT_LIST_DIR}/gap_gain.c")
file(SHA256 "${src}" digest)
if(NOT digest STREQUAL "4f06fd05840c5f3af8898458a33ee763980515e6a0a583f0ec7bb7a724e5e349" OR NOT OUT OR EXISTS "${OUT}")
  message(FATAL_ERROR "Expected pinned driver and unused OUT")
endif()
file(READ "${src}" code)
set(variant [=[
static void shape(float *x) {
    double m[FRAME];
    for (unsigned i = 0; i < FRAME; ++i)
        m[i] = (x[i ? i-1 : 0] + 2.0*x[i] + x[i+1 < FRAME ? i+1 : i]) * .25;
    for (unsigned i = 0; i < FRAME; ++i) {
        double mm = (m[i ? i-1 : 0] + 2.0*m[i] + m[i+1 < FRAME ? i+1 : i]) * .25;
        x[i] = (float)(2*m[i] - mm);
    }
}

static int process(]=])
string(REPLACE "static int process(" "${variant}" code "${code}")
string(REPLACE "for (unsigned i = 0; i < FRAME; ++i) frame[i] *= 0.875f;" "shape(frame);" code "${code}")
string(REPLACE "x[0] != 7" "x[0] != 7 || x[1] != 1.5f || x[2] != -.5f" code "${code}")
file(WRITE "${OUT}" "${code}")

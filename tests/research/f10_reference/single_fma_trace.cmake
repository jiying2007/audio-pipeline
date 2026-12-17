cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "cbb1f0fe495a0e5bdad5adb8765cd8d7e93244cffa592f387cfce652ebfb814b" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 337 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "static void correct_output(" [=[#include <stdio.h>
static int observed_arm;
static void correct_output(]=] code "${code}")
string(REPLACE "            echo_out[i] += c->confidence*delta;" [=[            if (observed_arm == 2) {
                const float record[] = {e, c->confidence, delta, out[i]};
                if (fwrite(record, sizeof record, 1, stderr) != 1) return;
            }
            echo_out[i] += c->confidence*delta;]=] code "${code}")
string(REPLACE "            gate_start(&correction, pause);" "            observed_arm = arm;\n            gate_start(&correction, pause);" code "${code}")
file(WRITE "${OUT}" "${code}")

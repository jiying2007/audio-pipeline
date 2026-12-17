cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "f95e729a50a6a3408972723ffb7b9d86f537facafc423b2e498166a6b6a50ab9" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 342 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "static void correct_output(" [=[#include <stdio.h>
static int observed_arm;
static void correct_output(]=] code "${code}")
string(REPLACE "            echo_out[i] += c->confidence*delta;" [=[            if (observed_arm == 2 || observed_arm == 4) {
                const float record[] = {(float)observed_arm, (float)offset, e, c->confidence, delta, out[i]};
                if (fwrite(record, sizeof record, 1, stderr) != 1) return;
            }
            echo_out[i] += c->confidence*delta;]=] code "${code}")
string(REPLACE "            gate_start(&correction, pause);" "            observed_arm = arm;\n            gate_start(&correction, pause);" code "${code}")
file(WRITE "${OUT}" "${code}")

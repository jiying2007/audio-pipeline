cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "e49858464f6300079f1f1a9901ff2c48a0c0a79910d3e25cd6d64c35ac15a49e" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-223 probe and fresh destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "static void correct_output(" [=[/* Single-process offline intervention only. */
static float recorded[5][400], observed;
static int pass, arm_id, frame_id;
static void correct_output(]=] code "${code}")
string(REPLACE "const float gain = projected_gain(cross, power);" [=[const float own = projected_gain(cross, power);
    if (!pass) recorded[arm_id][frame_id] = own;
    const float gain = pass == 2 ? recorded[arm_id][frame_id] : own;
    observed = gain;]=] code "${code}")
string(REPLACE "if (fread(input, 1, sizeof(input), stdin) != sizeof(input) ||
        fgetc(stdin) != EOF || ferror(stdin)) return 2;" [=[static int16_t pair[2][400][320];
    if (fread(pair, 1, sizeof(pair), stdin) != sizeof(pair) ||
        fgetc(stdin) != EOF || ferror(stdin)) return 2;
    for (pass = 0; pass < 3; ++pass) {
    memcpy(input, pair[pass != 0], sizeof(input));]=] code "${code}")
string(REPLACE "correct_output(&correction," "arm_id = arm; frame_id = f;\n            correct_output(&correction," code "${code}")
string(REPLACE "if (fwrite(out," "if (fwrite(&observed, sizeof(observed), 1, stdout) != 1) return 3;\n            if (fwrite(out," code "${code}")
string(REPLACE "return fflush(stdout)" "}\n    return fflush(stdout)" code "${code}")
if(NOT code MATCHES "pass == 2" OR NOT code MATCHES "pass < 3")
    message(FATAL_ERROR "Projection hook missing")
endif()
file(WRITE "${OUT}" "${code}")

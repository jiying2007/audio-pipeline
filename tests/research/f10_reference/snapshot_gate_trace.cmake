cmake_minimum_required(VERSION 3.16)
set(output "${OUT}")
if(EXISTS "${output}")
    message(FATAL_ERROR "Expected fresh output")
endif()
set(OUT "${output}.308")
include("${CMAKE_CURRENT_LIST_DIR}/snapshot_partition_gate.cmake")
file(SHA256 "${output}.308" sha)
if(NOT sha STREQUAL "3647b0936d46904035fc8e9b9582d108506ac3673a717dbf2350f9579d2aa687")
    message(FATAL_ERROR "Unexpected gate source")
endif()
file(READ "${output}.308" source)
string(REPLACE "            gate_end(&correction);" [=[            if ((arm == 2 || arm == 4) && f == 200+n) {
                const double audit[] = { correction.frozen.mic, correction.frozen.error,
                    correction.confidence, correction.repeated, correction.apply };
                if (fwrite(audit, sizeof(audit), 1, stderr) != 1 ||
                    fwrite(correction.snapshot[correction.next], sizeof(float), 768, stderr) != 768)
                    return 6;
            }
            gate_end(&correction);]=] unit "${source}")
if(unit STREQUAL source)
    message(FATAL_ERROR "No gate site")
endif()
file(WRITE "${output}" "${unit}")

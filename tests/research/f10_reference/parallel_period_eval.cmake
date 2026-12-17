cmake_minimum_required(VERSION 3.16)
set(period "${CMAKE_CURRENT_LIST_DIR}/period_gap.py")
file(SHA256 "${period}" p)
file(SHA256 "${BASE}" b)
if(NOT p STREQUAL "509be27846a3a642076335e266aef4261ce542d60d831ae7919503107bc6c058" OR
   NOT b STREQUAL "65154338b1154310e31418cfa24e32b510aca87100a715842c39dfa76238b451" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen period and recovery drivers and unused destination")
endif()
# After two serial timeouts, schedule ordinary child processes in groups of ten.
# Preserve all comparisons, order, fixtures and the 90 second overall limit.
file(READ "${period}" code)
string(FIND "${code}" "if __name__" end)
string(SUBSTRING "${code}" 0 ${end} code)
string(REPLACE "            for n in LENGTHS:" [=[            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=4) as workers:
                jobs = {(exe, n): workers.submit(run, exe, data, n)
                        for n in LENGTHS for exe in (parent, probe)}
            for n in LENGTHS:]=] code "${code}")
string(REPLACE "run(parent, data, n), run(probe, data, n)" "jobs[parent, n].result(), jobs[probe, n].result()" code "${code}")
file(READ "${BASE}" driver)
string(REPLACE "from period_gap import REFERENCE, evaluate" "${code}" driver "${driver}")
file(WRITE "${OUT}" "${driver}")

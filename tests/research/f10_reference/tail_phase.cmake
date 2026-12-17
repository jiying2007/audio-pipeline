# Diagnostic only. Keep the accepted and rejected choices of FE-F10-136.
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "c986d53ab5a511bcce39e98e332adab3ab069bcb35e701432302796483f04a4c" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected original cycle probe and fresh output")
endif()
file(READ "${BASE}" body)
string(REPLACE "if (!(gain > 0)) return 0;" [=[if (!(gain > 0)) return 0;
    if (trace_step) fprintf(stderr, "%u %u %a\n", trace_step, period, (double)gain);]=] body "${body}")
string(REPLACE "prepare_reference(&state," "trace_step = arm*400+f;\n            prepare_reference(&state," body "${body}")
file(WRITE "${OUT}" "#include <stdio.h>\nstatic unsigned trace_step;\n${body}")

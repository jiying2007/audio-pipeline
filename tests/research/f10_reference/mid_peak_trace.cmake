# FE-F10-170. Instrument the isolated FE-F10-169 build only.
include("${CMAKE_CURRENT_LIST_DIR}/history_ceiling.cmake")
file(READ "${OUT}/spatial.c" body)
string(REPLACE "static void process_bins" "static double trace[5];\nstatic void process_bins" body "${body}")
string(REPLACE "total = fmin(total, history);" [=[trace[0] = total;
    trace[1] = 1.0+(float)(fmax(.5, (total-noise)/fmax(total, 1e-15))-1);
    total = fmin(total, history);]=] body "${body}")
string(REPLACE "fmax(total, 1e-15))-1);\n    for (int k = 0;" "fmax(total, 1e-15))-1);\n    trace[2] = 1.0+delta;\n    for (int k = 0;" body "${body}")
file(WRITE "${OUT}/spatial.c" "${body}")
file(READ "${BASE}/follow_probe.c" probe)
string(REPLACE "out[160] = (float)vote;" [=[out[160] = (float)vote;
        if (flag) {
            unsigned slot = (a.dsp.pos+100)%101;
            trace[3] = a.peak[slot];
            trace[4] = a.sign[slot];
            if (fwrite(trace, sizeof(double), 5, stdout) != 5) return 14;
        }]=] probe "${probe}")
file(WRITE "${OUT}/follow_probe.c" "${probe}")

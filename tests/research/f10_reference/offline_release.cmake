cmake_minimum_required(VERSION 3.16)
function(pin name expected)
    file(SHA256 "${BASE}/${name}" sha)
    if(NOT sha STREQUAL expected)
        message(FATAL_ERROR "177 input drift")
    endif()
endfunction()
pin(follow_stream.c 220c1459e7482f14d50f4e36515873bd7d43294f06af61f3f5f13269f30bcf12)
pin(follow_probe.c 1fb39ba4d7e8a8b530670ab78d3e60a6339a409f2cfca4aa262f3def0174794f)
pin(spatial.c b2e7fafa23e197b899dd846dc603eeb3638699e6847f5022b4eb291c5ead3fee)
pin(spatial.h 2e73b6a54f90c200954975c7993046833649a9253fa8970ce9a93473979c385a)
pin(recombine.inc f73d8fafc2f75478ba2b603743b9c10784874b7e3221b135f180ba8c93996aa6)
if(EXISTS "${OUT}")
    message(FATAL_ERROR "Use fresh output")
endif()
file(COPY "${BASE}/spatial.h" "${BASE}/recombine.inc" DESTINATION "${OUT}")
file(READ "${BASE}/spatial.c" spatial)
string(REPLACE "(float)(fmax(.5, (total-noise)" "offline_force ? -.5f : (float)(fmax(.5, (total-noise)" spatial "${spatial}")
file(WRITE "${OUT}/spatial.c" "static int offline_force;\n${spatial}")
file(READ "${BASE}/follow_stream.c" stream)
string(REPLACE "process_bins(s);\n    if (mask)" [=[offline_force = offline_release && mask;
    process_bins(s);
    if (mask && !offline_force)]=] stream "${stream}")
file(WRITE "${OUT}/follow_stream.c" "static int offline_release;\n${stream}")
file(READ "${BASE}/follow_probe.c" probe)
string(REPLACE "if (argc != 1 ||" [=[int threshold = 330, j = -1;
    if (argc == 2) {
        if (!argv[1][0] || strlen(argv[1]) > 3 ||
            strspn(argv[1], "0123456789") != strlen(argv[1])) return 28;
        threshold = atoi(argv[1]);
        if (threshold >= 330) return 28;
    }
    if (argc > 2 ||]=] probe "${probe}")
string(REPLACE "int vote = follow_step" "offline_release = j++ >= threshold;\n        int vote = follow_step" probe "${probe}")
file(WRITE "${OUT}/follow_probe.c" "#include <stdlib.h>\n${probe}")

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
file(COPY "${BASE}/spatial.c" DESTINATION "${OUT}")
file(READ "${BASE}/follow_stream.c" code)
string(REPLACE "double background, reference;" "double background, reference, cutoff;" code "${code}")
string(REPLACE "f->background = mid;" "f->cutoff = 0; f->background = mid;" code "${code}")
string(REPLACE "if (!active) f->run" "if (!active) f->cutoff = 0;\n    if (!active) f->run" code "${code}")
string(REPLACE "if (released(f, power, near || rise, hot)) return 0;" [=[const int original = released(f, power, near || rise, hot);
    if (!power || near || rise || n < 20) {
        f->cutoff = 0;
    } else {
        double old = 0, high_old = 0;
        for (unsigned age = 10; age < 20; ++age) {
            unsigned slot = (pos+101-age)%101;
            old += f->level[slot];
            high_old += f->high[slot];
        }
        const double scale = 10*f->reference;
        const double limit = .5*old/fmax(1., high_old/scale);
        const double now = levels/fmax(1., upper/scale);
        if (f->cutoff > 0) {
            if (now > f->cutoff) f->cutoff = 0;
        } else if (limit > 0 && now <= limit) {
            f->cutoff = limit;
        }
    }
    if (original || f->cutoff > 0) return 0;]=] code "${code}")
file(WRITE "${OUT}/follow_stream.c" "${code}")
file(READ "${BASE}/follow_probe.c" probe)
string(REPLACE "return 19;" "return 19;\n    a.cutoff = 1;\n    if (follow_step(&a, input, 0, out) || a.cutoff) return 28;\n    a.cutoff = 1;\n    if (follow_init(&a, quiet, 1, 1) || a.cutoff) return 29;" probe "${probe}")
file(WRITE "${OUT}/follow_probe.c" "${probe}")

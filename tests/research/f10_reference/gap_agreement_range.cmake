cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "4cd6a62e539e2eaa8d4da9997b9df7e4569d39d2ebd1ad967a5cf9bd07be0d8b" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected 387 source and unused output")
endif()
file(READ "${BASE}" code)
string(REPLACE "    float confidence;" "    float confidence;\n    unsigned intersects;" code "${code}")
string(REPLACE "c->apply = c->confidence >= low && c->confidence <= high;"
    "c->apply = (c->confidence >= low && c->confidence <= high) || (!c->repeated && c->intersects);" code "${code}")
string(REPLACE "    if (s->taps != 768 || s->active_taps != 768) return 0;"
    "    c->intersects = 0;\n    if (s->taps != 768 || s->active_taps != 768) return 0;" code "${code}")
string(REPLACE "        c->confidence = agreement(cycle, period, lost, ref);"
[=[        c->confidence = agreement(cycle, period, lost, ref);
        if (!c->repeated && c->confidence > 0) {
            double x = 0, y = 0, z = 0;
            for (unsigned i = 0; i < 160; ++i) {
                const double p = cycle[(lost+i)%period], r = ref[i];
                x += p*p;
                y += r*r;
                z += 2*p*r;
            }
            if (x > 0 && y > 0) {
                const double t = fmin(1.01, fmax(.99, sqrt(x/y)));
                const double l = .99*z/(x+.99*.99*y);
                const double h = 1.01*z/(x+1.01*1.01*y);
                c->intersects = ((float)fmin(l,h) <= 152.f/256 &&
                                 (float)(t*z/(x+t*t*y)) >= 151.f/256);
            }
        }]=] code "${code}")
string(REPLACE "            gate_start(&correction, pause);"
[=[            const int returning = correction.missing && !pause;
            gate_start(&correction, pause);
            if (returning)
                fprintf(stderr, "%d %d %a %u %u\n", arm, f, (double)correction.confidence,
                        correction.repeated, correction.apply);]=] code "${code}")
if(NOT code MATCHES "c->intersects = 0" OR NOT code MATCHES "const int returning")
    message(FATAL_ERROR "Missing insertion")
endif()
file(WRITE "${OUT}" "${code}")

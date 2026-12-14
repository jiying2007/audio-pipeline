cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "8f1a29382c0ea5be851ffa801546cc3fb772a4e80c7219771d166d6b47cdffdc" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 331 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "    float confidence, gate_score;" "    float confidence, gate_score, support;\n    unsigned observed_period;" code "${code}")
string(REPLACE "        c->gate_score = gate_cosine" [=[        c->observed_period = period;
        c->support = (float)(similarity(end-80, end-80-period) * gate_cosine(cycle, period, lost, ref));
        c->gate_score = gate_cosine]=] code "${code}")
string(REPLACE "            prepare_reference(&state, &span, &correction, ref, pause);" [=[            int returning = correction.missing && !pause;
            correction.observed_period = 0;
            correction.support = 0;
            prepare_reference(&state, &span, &correction, ref, pause);]=] code "${code}")
string(REPLACE "            gate_start(&correction, pause);" [=[            gate_start(&correction, pause);
            if (returning && fprintf(stderr, "%d %d %a %d %d %u %a\n", arm, f,
                    (double)correction.gate_score, (int)correction.repeated,
                    (int)correction.apply, correction.observed_period,
                    (double)correction.support) < 0) return 25;]=] code "${code}")
file(WRITE "${OUT}" "${code}")

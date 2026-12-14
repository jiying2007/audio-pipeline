cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "7e777e2298696a8e3ed1fd0ed05dda474b663e17478ece8770631f05c20de221" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 314 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "    float confidence;" "    float confidence, gate_score;" code "${code}")
string(REPLACE "c->confidence >= low && c->confidence <= high" "c->gate_score >= low && c->gate_score <= high" code "${code}")
string(REPLACE "c.confidence = (" "c.gate_score = (" code "${code}")
string(REPLACE "static int restore_period(" [=[static float gate_cosine(const float *cycle, unsigned period, unsigned lost,
                         const float *ref) {
    double cross = 0, pp = 0, rr = 0;
    for (unsigned i = 0; i < 160; ++i) {
        double p = cycle[(lost+i)%period], r = ref[i];
        cross += p*r;
        pp += p*p;
        rr += r*r;
    }
    return projected_gain(cross, sqrt(pp*rr));
}

static int check_cosine(void) {
    float cycle[2] = {1, 0}, ref[160] = {0};
    if (gate_cosine(cycle, 2, 160, ref) != 0.f) return 28;
    for (unsigned i = 0; i < 160; ++i) ref[i] = i%2 ? 4.f : 3.f;
    if (gate_cosine(cycle, 2, 160, ref) != .6f) return 29;
    for (unsigned i = 0; i < 160; ++i) ref[i] *= .5f;
    if (gate_cosine(cycle, 2, 160, ref) != .6f) return 30;
    cycle[0] = -1.f;
    if (gate_cosine(cycle, 2, 160, ref) != 0.f) return 31;
    return 0;
}

static int restore_period(]=] code "${code}")
string(REPLACE "        c->confidence = agreement" [=[        c->gate_score = gate_cosine(cycle, period, lost, ref);
        c->confidence = agreement]=] code "${code}")
string(REPLACE "    if (check_gate())" "    if (check_cosine()) return 32;\n    if (check_gate())" code "${code}")
file(WRITE "${OUT}" "${code}")

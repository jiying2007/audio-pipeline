cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "3e1774615740359b6e719f9123623f300382181a786318992c34299d91dbedc9" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected FE-F10-237 and fresh output")
endif()
file(READ "${BASE}" code)
string(REPLACE "} correction_t;" [=[} correction_t;

static int stable_pair(const correction_t *c) {
    double power = 0, drift = 0;
    for (unsigned i = 0; i < 768; ++i) {
        const double old = c->snapshot[c->next][i];
        const double d = c->snapshot[c->next ^ 1u][i] - old;
        power += old * old;
        drift += d * d;
    }
    return power > 0 && drift <= .25 * power;
}]=] code "${code}")
string(REPLACE "c->confidence = agreement(cycle, period, lost, ref);"
    "c->confidence = stable_pair(c) ? agreement(cycle, period, lost, ref) : 0.f;" code "${code}")
string(REPLACE "if (check_correction()) return 18;" [=[if (check_correction()) return 18;
    if (stable_pair(&test)) return 19;
    test.snapshot[0][767] = 2;
    test.snapshot[1][767] = 1;
    if (!stable_pair(&test)) return 20;
    test.next = 1;
    if (stable_pair(&test)) return 21;
    memset(&test, 0, sizeof(test));]=] code "${code}")
if(NOT code MATCHES "stable_pair\\(c\\) \\?" OR NOT code MATCHES "return 21;")
    message(FATAL_ERROR "Gate drift")
endif()
file(WRITE "${OUT}" "${code}")

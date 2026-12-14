cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "3e1774615740359b6e719f9123623f300382181a786318992c34299d91dbedc9" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected frozen 237 and unused output")
endif()
file(READ "${BASE}" code)
string(REPLACE "unsigned next, phase;" [=[unsigned next, phase, observing, valid;
    double error, power, best;]=] code "${code}")
string(REPLACE "static void advance_correction" [=[static void finish_block(correction_t *c) {
    if (!c->observing || ++c->phase < 16) return;
    if (c->error < c->power && (!c->valid || c->error < c->best*c->power)) {
        c->next ^= 1u;
        c->valid = 1;
        c->best = c->error/c->power;
    }
    c->phase = 0;
    c->observing = 0;
}

static void advance_correction]=] code "${code}")
string(REPLACE [=[    if (missing) return;
    /* The next slot to overwrite contains the older checkpoint, or initial zeros. */
    if (!s->missing && !c->live && s->active_taps == 768 && s->taps == 768) {
        if (!c->phase) {
            memcpy(c->snapshot[c->next], s->weights, sizeof(c->snapshot[0]));
            c->next ^= 1u;
        }
        c->phase = (c->phase + 1u) % 16u;
    }]=] [=[    c->observing = !missing && !s->missing && !c->live &&
                   s->active_taps == 768 && s->taps == 768;
    if (!c->observing) c->phase = 0;
    if (missing) return;
    if (c->observing && !c->phase) {
        memcpy(c->snapshot[c->next ^ 1u], s->weights, sizeof(c->snapshot[0]));
        c->error = c->power = 0;
    }]=] code "${code}")
string(REPLACE "if (i+1 < c->live" [=[if (c->observing) {
            const double residual = (double)mic[i] -
                ap_kernel_dot_f32(c->snapshot[c->next ^ 1u], hist, taps);
            c->error += residual*residual;
            c->power += (double)mic[i]*mic[i];
        }
        if (i+1 < c->live]=] code "${code}")
string(REPLACE "correct_output(const correction_t *c" "correct_output(correction_t *c" code "${code}")
string(REPLACE "advance_correction(&correction);" "finish_block(&correction);\n            advance_correction(&correction);" code "${code}")
string(REPLACE "if (check_correction()) return 18;" [=[if (check_correction()) return 18;
    test.observing = 1;
    for (int i = 0; i < 16; ++i) finish_block(&test);
    if (test.valid || test.phase) return 19;
    test.observing = 1; test.error = 1; test.power = 4;
    for (int i = 0; i < 15; ++i) finish_block(&test);
    if (test.valid) return 20;
    finish_block(&test);
    if (test.next != 1 || !test.valid || test.best != .25) return 21;
    test.observing = 1; test.error = 2;
    for (int i = 0; i < 16; ++i) finish_block(&test);
    if (test.next != 1 || test.best != .25) return 22;
    memset(&test, 0, sizeof(test));]=] code "${code}")
if(NOT code MATCHES "c->observing = !missing" OR NOT code MATCHES "residual\\*residual" OR NOT code MATCHES "finish_block\\(&correction")
    message(FATAL_ERROR "Missing validation path")
endif()
file(WRITE "${OUT}" "${code}")

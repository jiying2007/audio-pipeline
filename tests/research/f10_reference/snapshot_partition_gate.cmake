cmake_minimum_required(VERSION 3.16)
set(dest "${OUT}")
if(EXISTS "${dest}")
    message(FATAL_ERROR "Expected fresh output")
endif()
set(OUT "${dest}.291")
include("${CMAKE_CURRENT_LIST_DIR}/snapshot_interval.cmake")
file(SHA256 "${OUT}" digest)
if(NOT digest STREQUAL "9f0b4d632339f17512e63f6435eed80c6e150f47d1062ab57b720b1f660ebdb1")
    message(FATAL_ERROR "Unexpected snapshot source")
endif()
file(READ "${OUT}" source)
string(REPLACE "    float confidence;" [=[    float confidence;
    struct power_pair { double mic, error; } window[32], frame, frozen;
    unsigned cursor, available, hold, missing, repeated, apply;]=] source "${source}")
string(REPLACE "static void advance_correction" [=[static void gate_start(correction_t *c, int lost) {
    if (lost && !c->missing) {
        c->repeated = c->hold != 0;
        if (!c->repeated) {
            c->frozen = (struct power_pair){0};
            if (c->available == 32) {
                for (unsigned i = 0; i < 16; ++i) {
                    const struct power_pair *p = &c->window[(c->cursor+i)%32u];
                    c->frozen.mic += p->mic;
                    c->frozen.error += p->error;
                }
            }
        }
        c->cursor = c->available = 0;
    } else if (!lost && c->missing) {
        c->hold = 5;
        const double limit = c->repeated ? 4./8 : 3./16;
        const float floor_gain = c->repeated ? 7.f/8 : 9.f/16;
        c->apply = c->frozen.mic > 0 && c->frozen.error <= limit*c->frozen.mic &&
                   c->confidence >= floor_gain;
    }
    c->missing = lost != 0;
    c->frame = (struct power_pair){0};
}

static void gate_end(correction_t *c) {
    if (c->missing) return;
    if (c->hold) --c->hold;
    c->window[c->cursor] = c->frame;
    c->cursor = (c->cursor+1u)%32u;
    if (c->available < 32) ++c->available;
}

static int check_gate(void) {
    correction_t c = {0};
    c.confidence = 1.f;
    gate_start(&c, 1);
    gate_start(&c, 0);
    if (c.apply) return 23;
    for (int i=0; i<33; ++i) {
        gate_start(&c, 0);
        c.frame = (struct power_pair){16, i > 0 && i <= 16 ? 3 : 20};
        gate_end(&c);
    }
    gate_start(&c, 1);
    gate_start(&c, 1);
    c.confidence = 9.f/16;
    gate_start(&c, 0);
    if (!c.apply || c.repeated) return 24;
    gate_end(&c);
    gate_start(&c, 1);
    c.frozen.error = c.frozen.mic/2;
    c.confidence = 7.f/8;
    gate_start(&c, 0);
    if (!c.repeated || !c.apply) return 25;
    for (int i=0; i<5; ++i) gate_end(&c);
    gate_start(&c, 1);
    gate_start(&c, 0);
    return c.repeated || c.apply ? 26 : 0;
}

static void advance_correction]=] source "${source}")
string(REPLACE "if (check_correction()) return 18;" "if (check_gate()) return 27;\n    if (check_correction()) return 18;" source "${source}")
string(REPLACE "correct_output(const correction_t *c" "correct_output(correction_t *c" source "${source}")
string(REPLACE "        if (i+1 < c->live" [=[        c->frame.mic += (double)mic[i]*mic[i];
        c->frame.error += (double)e*e;
        if (c->apply && i+1 < c->live]=] source "${source}")
string(REPLACE "            correct_output(&correction," "            gate_start(&correction, pause);\n            correct_output(&correction," source "${source}")
string(REPLACE "            advance_correction(&correction);" "            gate_end(&correction);\n            advance_correction(&correction);" source "${source}")
if(NOT source MATCHES "gate_start.*pause" OR NOT source MATCHES "gate_end.*correction" OR NOT source MATCHES "c->apply &&")
    message(FATAL_ERROR "Missing gate")
endif()
file(WRITE "${dest}" "${source}")

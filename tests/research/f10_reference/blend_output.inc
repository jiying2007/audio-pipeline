/* Only the marked-gap experiment uses this fixed 768-tap frame layout. */
typedef struct {
    float sample[768];
    unsigned live;
} correction_t;

static void advance_correction(correction_t *c) {
    if (!c->live) return;
    memmove(c->sample, c->sample+160, 608*sizeof(float));
    memset(c->sample+608, 0, 160*sizeof(float));
    c->live = c->live > 160 ? c->live-160 : 0;
}

static int check_correction(void) {
    correction_t c = {{0}, 768};
    c.sample[767] = 1.f;
    for (unsigned i = 1; i <= 4; ++i) {
        advance_correction(&c);
        if (c.live != 768-160*i || c.sample[767-160*i] != 1.f ||
            c.sample[767] != 0.f) return 15;
    }
    advance_correction(&c);
    if (c.live) return 16;
    for (unsigned i = 0; i < 768; ++i) if (c.sample[i] != 0.f) return 17;
    return 0;
}

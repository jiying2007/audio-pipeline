/* Private fixed-frame probe. A zero limit means there is no estimate to exclude. */
static void prepare_reference(ap_aec_state_t *s, unsigned *received,
                              const float *ref, int missing) {
    if (missing) return;
    if (s->missing) {
        int filled = restore_period(s, ref, *received);
        if (filled || *received) *received = 160;
    } else if (*received) {
        *received += 160;
        if (*received >= s->active_taps) *received = 0;
    }
}

static int check_expiry(void) {
    ap_aec_state_t s = {0};
    s.active_taps = 768;
    s.missing = 160;
    float ref[160];
    for (unsigned i = 0; i < 160; ++i) ref[i] = 1.f;
    for (unsigned i = 0; i < 2*AP_AEC_CAP; ++i) s.history[i] = 1.f;
    if (restore_period(&s, ref, 159)) return 6;
    if (!restore_period(&s, ref, 160)) return 7;
    /* The last 80 and the older history agree, the preceding 80 disagree. */
    for (unsigned i = 240; i < 320; ++i)
        s.history[AP_AEC_CAP-1-i] = s.history[2*AP_AEC_CAP-1-i] = -1.f;
    /* Lag 160 predicts the negative half-cycle at the recovery boundary. */
    for (unsigned i = 0; i < 160; ++i) ref[i] = -1.f;
    if (restore_period(&s, ref, 160) || !restore_period(&s, ref, 0)) return 8;
    unsigned received = 160;
    prepare_reference(&s, &received, ref, 1);
    if (received != 160 || s.history[AP_AEC_CAP-241] != -1.f) return 9;
    s.missing = 0;
    for (int i = 0; i < 4; ++i) prepare_reference(&s, &received, ref, 0);
    return received ? 10 : 0;
}

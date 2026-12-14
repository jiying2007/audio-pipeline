/* FE-F10-133, one tracker per fixed 768-tap, 160-sample experiment stream. */
typedef struct { unsigned age, length; } estimated_span;

static void expire_span(ap_aec_state_t *s, estimated_span *span) {
    const unsigned taps = s->active_taps;
    for (unsigned i = 0; i < span->length && span->age+i < taps; ++i) {
        unsigned pos = (s->pos + AP_AEC_CAP - 1u - span->age - i) % AP_AEC_CAP;
        s->history[pos] = s->history[pos+AP_AEC_CAP] = 0.f;
    }
    *span = (estimated_span){0};
}

static void prepare_reference(ap_aec_state_t *s, estimated_span *span,
                              const float *ref, int missing) {
    if (missing) {
        expire_span(s, span);
        return;
    }
    if (s->missing) {
        *span = (estimated_span){0};
        if (restore_period(s, ref)) span->length = s->missing;
    }
    if (span->length) {
        span->age += 160;
        if (span->age >= s->active_taps) *span = (estimated_span){0};
    }
}

static int check_expiry(void) {
    ap_aec_state_t s = {0};
    s.active_taps = 768;
    float ref[160] = {0};
    for (unsigned pos = 0; pos < AP_AEC_CAP; pos += 157) {
        s.pos = pos;
        for (unsigned age = 160; age <= 800; age += 160) {
            for (unsigned j = 0; j < 2*AP_AEC_CAP; ++j) s.history[j] = 1.f;
            estimated_span span = {age, 480};
            prepare_reference(&s, &span, ref, 1);
            if (span.age || span.length) return 6;
            for (unsigned j = 0; j < AP_AEC_CAP; ++j) {
                unsigned distance = (pos+AP_AEC_CAP-1-j)%AP_AEC_CAP;
                float want = distance >= age && distance < age+480 && distance < 768 ? 0.f : 1.f;
                if (s.history[j] != want || s.history[j+AP_AEC_CAP] != want) return 7;
            }
        }
    }
    estimated_span old = {640, 160}, other = {160, 320};
    prepare_reference(&s, &old, ref, 0);
    return old.age || old.length || other.age != 160 || other.length != 320 ? 8 : 0;
}

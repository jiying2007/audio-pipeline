#include <assert.h>

int main(void) {
    static stream s;
    int16_t pair[2*HOP] = {0};
    float out[HOP];
    assert(start(&s, 0) == 0);
    for (int f = 0; f < 410; ++f) {
        for (int j = 0; j < HOP; ++j)
            pair[HOP+j] = (int16_t)(((f*HOP+j) % 65536)-32768);
        assert(stream_step(&s, pair, out, NULL) >= 0);
        for (int i = 0; i < END+HOP; ++i) {
            const int index = f*HOP-END+i;
            assert(sample_at(&s.core.ns, i) == (index < 0 ? 0 : index%65536-32768));
        }
    }
    ap_pipeline_t *p = &s.core;
    pair[HOP]++;
    assert(!restore_reference(p, pair+HOP));
    pair[HOP]--;
    const unsigned last = (p->sync.next+AP_RENDER_CAP-1)%AP_RENDER_CAP;
    p->sync.render_ring[last] = 0.5f/32768.f;
    assert(!restore_reference(p, pair+HOP));
    p->sync.render_ring[last] = NAN;
    assert(!restore_reference(p, pair+HOP));
    assert(start(&s, 0) == 0);
    p->cfg.io_sample_rate_hz = 48000;
    assert(stream_step(&s, pair, out, NULL) == -1);
    assert(start(&s, 0) == 0);
    assert(ap_pipeline_push_render(p, pair+HOP, HOP) == AP_OK);
    assert(stream_step(&s, pair, out, NULL) == -1);
    assert(start(&s, 0) == 0);
    p->sync.next = 1;
    assert(stream_step(&s, pair, out, NULL) == -1);
    assert(start(&s, 0) == 0);
    assert(stream_step(&s, pair, out, NULL) >= 0);
    for (unsigned i = 0; i < END; ++i) assert(sample_at(&p->ns, i) == 0);
    puts("65536 codes, 410 frames, 6 refusals and reset verified");
    return 0;
}

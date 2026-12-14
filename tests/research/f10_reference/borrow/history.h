/* Private to F10-61. The two scratch arrays are dead after both NS calls. */
#include <math.h>
_Static_assert(sizeof(((ap_ns_state_t *)0)->spectrum) >= END*sizeof(int16_t), "past");
_Static_assert(sizeof(((ap_ns_state_t *)0)->echo_power) >= HOP*sizeof(int16_t), "now");
_Static_assert(AP_RENDER_CAP >= END+HOP, "insufficient render history");

static inline int32_t sample_at(const ap_ns_state_t *ns, unsigned i) {
    const unsigned char *past = (const unsigned char *)&ns->spectrum;
    const unsigned char *now = (const unsigned char *)&ns->echo_power;
    int16_t sample;
    memcpy(&sample, i < END ? past+i*sizeof(sample) : now+(i-END)*sizeof(sample),
           sizeof(sample));
    return sample;
}

static int aligned_stream(const ap_pipeline_t *p) {
    return p->cfg.io_sample_rate_hz == 16000 && p->cfg.internal_sample_rate_hz == 16000 &&
           p->cfg.mic_channels == 1 && p->io_frame == HOP && p->internal_frame == HOP &&
           p->sync.render_total % HOP == 0 &&
           p->sync.render_total/HOP == p->metrics.processed_frames &&
           p->sync.next == p->sync.render_total % AP_RENDER_CAP;
}

static int restore_reference(ap_pipeline_t *p, const int16_t *current) {
    if (!aligned_stream(p) || p->sync.render_total < HOP) return 0;
    unsigned char *past = (unsigned char *)&p->ns.spectrum;
    unsigned char *now = (unsigned char *)&p->ns.echo_power;
    unsigned pos = (p->sync.next + AP_RENDER_CAP - (END+HOP)) % AP_RENDER_CAP;
    for (unsigned i = 0; i < END+HOP; ++i) {
        float scaled = p->sync.render_total < END+HOP-i ? 0.f :
                       p->sync.render_ring[pos]*32768.f;
        if (!(scaled >= -32768.f && scaled <= 32767.f)) return 0;
        const int16_t value = (int16_t)scaled;
        if ((float)value != scaled || (i >= END && current[i-END] != value)) return 0;
        memcpy(i < END ? past+i*sizeof(value) : now+(i-END)*sizeof(value),
               &value, sizeof(value));
        if (++pos == AP_RENDER_CAP) pos = 0;
    }
    return 1;
}

static int64_t mic_dot(const ap_ns_state_t *ns, const int16_t *mic, unsigned offset, unsigned n) {
    int64_t sum = 0;
    for (unsigned i = 0; i < n; ++i) sum += mic[i]*sample_at(ns, offset+i);
    return sum;
}

static int64_t render_dot(const ap_ns_state_t *ns, unsigned a, unsigned b, unsigned n) {
    int64_t sum = 0;
    for (unsigned i = 0; i < n; ++i) sum += sample_at(ns, a+i)*sample_at(ns, b+i);
    return sum;
}

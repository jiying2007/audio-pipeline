/* Host probe, one stream per process. Only bin zero advances the ring. */
static float history[20];
static unsigned cursor;
static int center;
if (k == 0) {
    float total = 0, peak = 0;
    int index = 3;
    for (int j = 3; j <= 108; ++j) {
        const ap_complex_t z = s->spectrum[j];
        const float p = z.re*z.re + z.im*z.im;
        total += p;
        if (p > peak) {
            index = j;
            peak = p;
        }
    }
    float current = 0;
    if (index > 3 && index < 108) {
        const ap_complex_t l = s->spectrum[index-1], r = s->spectrum[index+1];
        const float left = l.re*l.re + l.im*l.im;
        const float right = r.re*r.re + r.im*r.im;
        const float mass = left + peak + right;
        if (mass > 0 && mass >= total*0.25f)
            current = (float)index + (right-left)/mass;
    }
    const float past = history[cursor];
    const float shift = fabsf(current-past);
    center = current > 0 && past > 0 && shift >= 0.125f && shift <= 2.0f ? index : -1;
    history[cursor] = current;
    cursor = (cursor+1)%20;
}
const float old = s->noise_tracker.estimate[k];

/* Included in the private observer only. One stream per process.
 * Candidate confirmation starts over at count 1, including after a reset. */
static float f10_correlation_sum;
static int f10_confirm(ap_sync_state_t *s, const float *mic, uint32_t samples,
                       uint32_t delay, uint32_t step) {
    const int ready = ap_sync_confirm_route_candidate(s, delay, step);
    if (s->route_candidate_confirmations == 1u)
        f10_correlation_sum = 0.0f;
    const int64_t start = (int64_t)s->render_total - samples - s->route_candidate_delay;
    float xx = 1.0e-12f, yy = 1.0e-12f, xy = 0.0f;
    for (uint32_t i = 0; i < samples; ++i) {
        const float x = ap_sync_render_absolute(s, start+i);
        xx += x*x;
        yy += mic[i]*mic[i];
        xy += x*mic[i];
    }
    f10_correlation_sum += xy / sqrtf(xx*yy);
    const float mean = f10_correlation_sum / AP_SYNC_ROUTE_CONFIRMATIONS;
    return ready && mean*mean >= AP_SYNC_MIN_CORRELATION_SQUARED;
}

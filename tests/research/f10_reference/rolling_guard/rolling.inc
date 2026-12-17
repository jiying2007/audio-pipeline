/* Each delay moves the 160-sample reference window one sample earlier.
 * Every sum is bounded by 160 * 32768^2. Keep the cross product order. */
static int reference_match(const ap_ns_state_t *ns, const double *pending, double energy_y) {
    const double threshold = 0.09861593667155269;
    int64_t energy_ref = 0;
    for (unsigned lag = 0; lag < LAGS; ++lag) {
        const unsigned start = END-HOP-lag;
        if (lag) {
            const int32_t add = sample_at(ns, start);
            const int32_t drop = sample_at(ns, start+HOP);
            energy_ref += (int64_t)add*add - (int64_t)drop*drop;
        }
        double cross = 0;
        for (unsigned j = 0; j < HOP; ++j) {
            const int32_t v = sample_at(ns, start+j);
            if (!lag) energy_ref += (int64_t)v*v;
            cross += pending[j]*v;
        }
        if (cross*cross > threshold*energy_y*energy_ref) return 1;
    }
    return 0;
}

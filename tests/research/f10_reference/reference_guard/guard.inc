/* At output i the pending residual belongs to frame i-1.
 * The restored samples at [END-HOP, END) are from that same frame. */
static int reference_match(const ap_ns_state_t *ns, const double *pending, double energy_y) {
    const double threshold = 0.09861593667155269;
    for (unsigned lag = 0; lag < LAGS; ++lag) {
        double cross = 0;
        int64_t energy_ref = 0;
        for (unsigned j = 0; j < HOP; ++j) {
            const int32_t v = sample_at(ns, END-HOP-lag+j);
            energy_ref += (int64_t)v*v;
            cross += pending[j]*v;
        }
        if (cross*cross > threshold*energy_y*energy_ref) return 1;
    }
    return 0;
}

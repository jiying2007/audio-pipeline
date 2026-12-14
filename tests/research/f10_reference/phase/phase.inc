/* Each frame header is followed by 160 synchronized secondary AEC samples.
 * As with peak.inc, history belongs to one process and one stream. */
if (k == 0) {
    static float last[160];
    float current[160];
    if (f != 160 || nfft != 512 || fread(current, sizeof(current), 1, stdin) != 1)
        exit(11);
    for (unsigned j = 0; j < f; ++j)
        if (!isfinite(current[j])) exit(12);
    if (center >= 0) {
        ap_complex_t z[512] = {{0}};
        for (unsigned j = 0; j < f; ++j) {
            z[j].re = last[j]*window[j];
            z[j+f].re = current[j]*window[f-1-j];
        }
        ap_fft(z, nfft, 0);
        const ap_complex_t a = s->spectrum[center], b = z[center];
        const double real = (double)a.re*b.re + (double)a.im*b.im;
        const double imag = (double)a.im*b.re - (double)a.re*b.im;
        const double limit = 3.141592653589793 * center / nfft;
        if (!(real > 0 && fabs(atan2(imag, real)) <= limit)) center = -1;
    }
    memcpy(last, current, sizeof(last));
}

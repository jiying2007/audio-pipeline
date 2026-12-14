/* Compute M, M^2 and M^3 with replicated edges at each stage.
 * At entry to iteration i only x[0..i-1] have been overwritten.
 * m and right hold M[i] and M[min(i+1,last)]. */
static void shape(float *x) {
    double m = (x[0] + 2.0*x[0] + x[1]) * .25;
    double right = (x[0] + 2.0*x[1] + x[2]) * .25;
    double q = (m + 2.0*m + right) * .25;
    double left = q;
    for (unsigned i = 0; i < FRAME; ++i) {
        double next = right;
        if (i+2 < FRAME)
            next = (x[i+1] + 2.0*x[i+2] + x[i+3 < FRAME ? i+3 : i+2]) * .25;
        double qr = i+1 < FRAME ? (m + 2.0*right + next) * .25 : q;
        double t = (left + 2.0*q + qr) * .25;
        x[i] = (float)(3*m - 3*q + t);
        m = right;
        right = next;
        left = q;
        q = qr;
    }
}

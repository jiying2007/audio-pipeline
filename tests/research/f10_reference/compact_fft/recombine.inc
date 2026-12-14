/* Within analyze64. Only the five bins with the same residue share inputs. */
_Static_assert(sizeof(s->data) + sizeof(s->work) == sizeof(s->forward), "FFT layout");
_Static_assert(offsetof(f10_spatial_t, data) == offsetof(f10_spatial_t, forward), "FFT origin");
for (int i = 0; i < 64; ++i) {
    f10_complex64_t row[5];
    for (int r = 0; r < 5; ++r) row[r] = s->forward[64*r+i];
    for (int k = i; k < 320; k += 64) {
        f10_complex64_t y = row[0];
        for (int r = 1; r < 5; ++r) {
            const f10_complex64_t z = multiply64(row[r], root64(s, (k*r)%320));
            y.re += z.re;
            y.im += z.im;
        }
        s->forward[k] = y;
    }
}
/* Read the original bytes before narrowing. A write ends before the next source. */
const unsigned char *bytes = (const unsigned char *)s + offsetof(f10_spatial_t, forward);
for (int k = 0; k < 320; ++k) {
    f10_complex64_t y;
    memcpy(&y, bytes+(size_t)k*sizeof(y), sizeof(y));
    s->data[k] = (ap_complex_t){(float)y.re, (float)y.im};
}

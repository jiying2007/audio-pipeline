/* FE-F10-56. Research-only S16 shadow residual, one state per stream. */
#include <float.h>
#include <stdint.h>
#include <string.h>

enum { HOP = 160, WINDOW = 1600, LAGS = 320, END = LAGS + WINDOW };
typedef struct {
    int16_t mic[WINDOW], ref[END + HOP];
    int64_t cross[LAGS], row[LAGS], power[LAGS];
    double a, b;
    unsigned k, j, warm;
} rolling_path;
_Static_assert(sizeof(rolling_path) <= 16384, "state budget");

void rolling_reset(rolling_path *s) {
    memset(s, 0, sizeof(*s));
}

/* 1600 * 32768^2 fits int64_t. Widen before accumulating each product. */
static int64_t dot(const int16_t *x, const int16_t *y, unsigned n) {
    int64_t sum = 0;
    for (unsigned i = 0; i < n; ++i) sum += (int32_t)x[i]*y[i];
    return sum;
}

/* Output uses the previous fit. The returned count is the number of
 * products for the two correlation scans, excluding energy and refit. */
unsigned rolling_step(rolling_path *s, const int16_t *mic, const int16_t *ref, double *y) {
    int16_t *r = s->ref + LAGS;
    memcpy(r + WINDOW, ref, HOP*sizeof(*ref));
    for (unsigned i = 0; i < HOP; ++i)
        y[i] = mic[i] - (s->a*r[WINDOW+i-s->k] + s->b*r[WINDOW+i-s->j]);

    if (s->warm < 12) ++s->warm;
    const unsigned length = s->warm == 11 ? HOP+1 : LAGS;
    unsigned k = 0;
    double best = -1, a = 0;
    int64_t power = dot(r+HOP, r+HOP, WINDOW);
    for (unsigned d = 0; d < LAGS; ++d) {
        const int16_t *q = r-d;
        s->cross[d] += dot(mic, q+WINDOW, HOP) - dot(s->mic, q, HOP);
        if (d) {
            const int32_t x = q[HOP], z = q[WINDOW+HOP];
            power += (int64_t)x*x - (int64_t)z*z;
        }
        s->power[d] = power;
        const double gain = power ? (double)s->cross[d]/power : 0;
        const double score = gain*s->cross[d];
        if (d < length && score > best) {
            best = score;
            k = d;
            a = gain;
        }
    }
    unsigned products = 2*HOP*LAGS;
    memmove(s->mic, s->mic+HOP, (WINDOW-HOP)*sizeof(*mic));
    memcpy(s->mic+WINDOW-HOP, mic, HOP*sizeof(*mic));
    if (s->warm >= 11) {
        const int rebuild = s->warm == 11 || s->k != k;
        const int16_t *first = r-k;
        products += (rebuild ? WINDOW : 2*HOP)*LAGS;
        best = 0;
        double match = 0;
        unsigned j = 0;
        for (unsigned d = 0; d < LAGS; ++d) {
            const int16_t *q = r-d;
            if (rebuild)
                s->row[d] = dot(first+HOP, q+HOP, WINDOW);
            else
                s->row[d] += dot(first+WINDOW, q+WINDOW, HOP) - dot(first, q, HOP);
            if (d >= length || d == k || !s->power[d]) continue;
            const double value = s->cross[d] - a*s->row[d];
            const double score = value*value/s->power[d];
            if (score > best) {
                best = score;
                match = value;
                j = d;
            }
        }
        double b = 0;
        const double p = (double)s->power[k]*s->power[j];
        const double det = p - (double)s->row[j]*s->row[j];
        if (best > 0 && det > DBL_EPSILON*p) {
            double energy = 0;
            for (unsigned i = 0; i < WINDOW; ++i) {
                const double e = s->mic[i] - a*first[HOP+i];
                energy += e*e;
            }
            const double trial = match*s->power[k]/det;
            /* Frozen sparse_path.PENALTY for 1600 samples / 320 lags. */
            if (trial*match > 0.011751901151068547*energy) {
                b = trial;
                a -= b*s->row[j]/s->power[k];
            }
        }
        s->k = k;
        s->j = j;
        s->a = a;
        s->b = b;
    }
    memmove(s->ref, s->ref+HOP, END*sizeof(*ref));
    return products;
}

#ifdef F10_HOST
#include <stdio.h>
#include <assert.h>
int main(void) {
    rolling_path s, other;
    rolling_reset(&s);
    rolling_reset(&other);
    unsigned max = 0, rebuilds = 0;
    uint64_t total = 0;
    for (unsigned i = 0; i < 400; ++i) {
        int16_t pair[2][HOP], zeros[HOP] = {0};
        double y[HOP], quiet[HOP];
        if (fread(pair, sizeof(pair), 1, stdin) != 1) return 2;
        unsigned count = rolling_step(&s, pair[0], pair[1], y);
        if (count > max) max = count;
        total += count;
        rebuilds += count == (WINDOW+2*HOP)*LAGS;
        rolling_step(&other, zeros, zeros, quiet);
        for (unsigned n = 0; n < HOP; ++n) assert(quiet[n] == 0);
        if (fwrite(y, sizeof(y), 1, stdout) != 1) return 3;
    }
    if (fgetc(stdin) != EOF || ferror(stdin)) return 4;
    rolling_reset(&s);
    rolling_reset(&other);
    assert(!memcmp(&s, &other, sizeof(s)));
    fprintf(stderr, "%zu %u %u %llu\n", sizeof(s), max, rebuilds, (unsigned long long)total);
    return 0;
}
#endif

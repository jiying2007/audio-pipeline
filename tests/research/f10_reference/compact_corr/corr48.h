/* Each rolling sum is bounded by WINDOW * 32768^2. Keep arithmetic in int64_t. */
#include <stdint.h>

_Static_assert((int64_t)WINDOW * (INT64_C(1) << 30) < (INT64_C(1) << 47),
               "correlation window exceeds signed 48-bit storage");

typedef struct {
    uint32_t low[LAGS];
    int16_t high[LAGS];
} corr48;
_Static_assert(sizeof(corr48) == 6 * LAGS, "unexpected correlation padding");

static inline int64_t corr_get(const corr48 *c, unsigned i) {
    return (int64_t)c->high[i] * INT64_C(4294967296) + c->low[i];
}

static inline void corr_set(corr48 *c, unsigned i, int64_t value) {
    /* Subtract the unsigned remainder before exact signed division. */
    const uint32_t low = (uint32_t)value;
    c->low[i] = low;
    c->high[i] = (int16_t)((value - low) / INT64_C(4294967296));
}
